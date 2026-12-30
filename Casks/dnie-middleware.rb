cask "dnie-middleware" do
  version "2.0.6"
  sha256 "189a6921d9324884dd745dec058c77d357e98ebe8fff376cdb026ad1eca0c667"

  url "https://www.dnielectronico.es/descargas/software_MACOS/libpkcs11-dnie-#{version}.pkg"
  name "DNIe Middleware"
  desc "Spanish electronic identity card middleware"
  homepage "https://www.dnielectronico.es/"

  livecheck do
    skip "The vendor page cannot be checked reliably by Homebrew livecheck"
  end

  depends_on macos: :tahoe

  pkg "libpkcs11-dnie-2.0.6.pkg"

  uninstall pkgutil: [
    "es.fnmt.FNMT-DNIe-Token.pkg",
    "libpkcs11-dnie",
  ]
end
