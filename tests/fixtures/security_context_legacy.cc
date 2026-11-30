// Minimal stand-in for runtime/bin/security_context_linux.cc (Dart <= 3.9.0 shape).
#include <openssl/bio.h>
#include <openssl/ssl.h>

namespace dart {
namespace bin {

void SSLCertContext::TrustBuiltinRoots() {
  if (bypass_trusting_system_roots()) {
  } else {
#if defined(DART_HOST_OS_ANDROID)
    const char* android_cacerts = "/system/etc/security/cacerts";
    LoadRootCertCache(android_cacerts);
    return;
#else
    LoadRootCertFile("/etc/ssl/certs/ca-certificates.crt");
#endif
  }
}

}  // namespace bin
}  // namespace dart
