import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = REPO / "tools/patch_security_context.py"
PEM = REPO / "certs/extra_roots.pem"
FIXTURES = REPO / "tests/fixtures"


class PatchSecurityContextTest(unittest.TestCase):
    def run_patch(self, source_text):
        root = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root)
        target = root / "runtime/bin/security_context_linux.cc"
        target.parent.mkdir(parents=True)
        target.write_text(source_text)
        proc = subprocess.run([sys.executable, str(SCRIPT), str(root), str(PEM)],
                              capture_output=True, text=True)
        return proc, target, root

    def assert_patched(self, fixture, call_after):
        proc, target, root = self.run_patch((FIXTURES / fixture).read_text())
        self.assertEqual(proc.returncode, 0, proc.stderr[-500:])
        self.assertIn("patched", proc.stdout)
        out = target.read_text()
        self.assertEqual(out.count("AddExtraRoots(context());"), 1)
        self.assertIn(call_after + "    AddExtraRoots(context());\n    return;\n", out)
        self.assertIn("#include <openssl/pem.h>\n", out)
        self.assertIn("static const char kExtraRoots[]", out)
        # The call must be inside the Android branch, before #else.
        self.assertLess(out.index("AddExtraRoots(context());"), out.index("#else"))
        # Second run is refused, so the file is never patched twice.
        again = subprocess.run([sys.executable, str(SCRIPT), str(root), str(PEM)],
                               capture_output=True, text=True)
        self.assertNotEqual(again.returncode, 0)
        self.assertIn("already patched", again.stderr)

    def test_legacy_android_cacerts(self):
        self.assert_patched("security_context_legacy.cc",
                            "    LoadRootCertCache(android_cacerts);\n")

    def test_apex_system_split(self):
        self.assert_patched("security_context_apex.cc",
                            "      LoadRootCertCache(android_system_cacerts);\n    }\n")

    def test_unknown_shape_fails_loudly(self):
        src = (FIXTURES / "security_context_apex.cc").read_text().replace(
            "android_system_cacerts", "something_else")
        proc, target, _ = self.run_patch(src)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("no known Android TrustBuiltinRoots anchor matched", proc.stderr)


if __name__ == "__main__":
    unittest.main()
