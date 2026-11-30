// Minimal stand-in for runtime/bin/security_context_linux.cc (newer Dart: APEX/system split).
#include <openssl/bio.h>
#include <openssl/ssl.h>

namespace dart {
namespace bin {

void SSLCertContext::TrustBuiltinRoots() {
  if (bypass_trusting_system_roots()) {
  } else {
#if defined(DART_HOST_OS_ANDROID)
    const char* android_apex_cacerts = "/apex/com.android.conscrypt/cacerts";
    const char* android_system_cacerts = "/system/etc/security/cacerts";
    if (IsNonEmptyDirectory(android_apex_cacerts)) {
      LoadRootCertCache(android_apex_cacerts);
    } else {
      LoadRootCertCache(android_system_cacerts);
    }
    return;
#else
    LoadRootCertFile("/etc/ssl/certs/ca-certificates.crt");
#endif
  }
}

}  // namespace bin
}  // namespace dart
