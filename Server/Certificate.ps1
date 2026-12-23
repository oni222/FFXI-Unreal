# PowerShell 7. Generate a private loopback certificate without installing a system trust root.
$ErrorActionPreference="Stop"
$dir=Join-Path $env:LOCALAPPDATA "RillASB\server"
$rsa=[Security.Cryptography.RSA]::Create(3072)
$req=[Security.Cryptography.X509Certificates.CertificateRequest]::new("CN=localhost",$rsa,[Security.Cryptography.HashAlgorithmName]::SHA256,[Security.Cryptography.RSASignaturePadding]::Pkcs1)
$san=[Security.Cryptography.X509Certificates.SubjectAlternativeNameBuilder]::new()
$san.AddIpAddress([Net.IPAddress]::Loopback)
$req.CertificateExtensions.Add($san.Build())
$cert=$req.CreateSelfSigned([DateTimeOffset]::UtcNow.AddMinutes(-5),[DateTimeOffset]::UtcNow.AddYears(1))
[IO.File]::WriteAllText("$dir\login.key",$rsa.ExportRSAPrivateKeyPem())
[IO.File]::WriteAllText("$dir\login.cert",$cert.ExportCertificatePem())
$rsa.Dispose()
