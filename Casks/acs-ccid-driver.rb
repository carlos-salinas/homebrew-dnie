cask "acs-ccid-driver" do
  version "1.1.13"
  sha256 "e85d62069686e3c2f4c158e811f45c9dad326da14fce91c8d3c0057937aae348"

  url "https://downloads.sourceforge.net/acsccid/acsccid_installer-#{version}.dmg"
  name "ACS CCID Driver"
  desc "PC/SC driver for ACS smart card readers"
  homepage "https://acsccid.sourceforge.io/"

  livecheck do
    url "https://acsccid.sourceforge.io/"
    regex(/acsccid[\s_-]+v?(\d+(?:\.\d+)+)/i)
  end

  pkg "acsccid_installer.pkg"

  uninstall pkgutil: [
    "com.acs.acsccid",
    "com.acs.ccid_remove_acs",
    "org.opensc.pcscd_autostart",
  ]
end
