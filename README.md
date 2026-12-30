# DNIe on macOS — Homebrew + chezmoi

For macOS 26+ on Apple Silicon (also intended for Intel where vendor packages support it). The official Homebrew formula `opensc` and casks `firefox`, `autofirma` already exist. Two custom casks are generated on your Mac from upstream installers:
- `dnie-middleware` 2.0.6 (Policía Nacional's PKCS#11 middleware)
- `acs-ccid-driver` 1.1.13 (optional ACS PC/SC driver from the ACSCCID project)

macOS already ships CCID/PCSC. Do not install the optional ACS driver unless needed. AutoFirma bundles Java; a separate JDK is not needed. A valid DNIe, PIN, and current certificates remain external prerequisites. Do not store PINs, certificates, or personal data in Git.

## 1. Generate a personal tap

First create a GitHub repository named `homebrew-dnie` (private is fine; configure your Git authentication on each Mac). Clone it locally. Run this from the extracted bundle on macOS:

```sh
python3 tap/generate-casks.py --output /path/to/homebrew-dnie/Casks
```

Use `--only-dnie` or `--only-acs` to generate just one cask. The generator downloads the published versions over HTTPS, verifies the DNIe vendor-published MD5 as an additional integrity check, prints package signatures and identifiers, computes SHA-256 from the actual downloads, and asks before writing. Review the signers, receipts, payload and Ruby definitions. It does NOT install the packages. The ACS disk image contains installer and uninstaller packages; the generator selects only the exact `acsccid_installer.pkg` name and stops if that expectation changes. If download, signature inspection, expansion or package discovery fails, stop and inspect the vendor installer; never use `sha256 :no_check` as a workaround. A printed signature is not a substitute for checking the signer.

The download assets were not accessible from the preparation environment, so their signatures, SHA-256, internal paths and receipt IDs were not independently verified here. Actual generation and install must be tested on macOS. The ACS standalone DMG is published by the ACSCCID project; it is not assumed byte-identical to the driver's ZIP on the ACS product page.

Review generated files and commit them to your tap repository. Then:

```sh
brew tap carlos-salinas/dnie
brew audit --cask --new carlos-salinas/dnie/dnie-middleware
brew audit --cask --new carlos-salinas/dnie/acs-ccid-driver
brew install --cask carlos-salinas/dnie/dnie-middleware
```

The DNIe vendor page is not reliably readable by Homebrew's livecheck, so its cask is intentionally skipped by automated version checks. Check the official download page and update the URL, version and published MD5 in the generator when the vendor releases a newer installer.

If using the optional ACS driver, audit and install its fully qualified cask too. Review the automatic uninstall receipt list before uninstalling any package. The casks do not alter SIP, Gatekeeper, CCID preferences or browser policies.

## 2. Integrate with chezmoi

Copy/merge the two files in `chezmoi/` into `chezmoi source-path`, including the hidden `.chezmoidata` directory. Replace the tap owner in the YAML; set `installACSDriver: true` only if you need that driver and published its cask. If you already manage a Brewfile, merge these package declarations into the existing manifest instead of creating duplicate package scripts.

```sh
chezmoi diff
chezmoi apply --dry-run --verbose
chezmoi apply
```

This macOS-only script invokes brew bundle when its rendered content changes; it adds missing packages and does not upgrade all the rest of your packages or uninstall them. To repair manually removed software or upgrade selected packages later, use brew directly or re-run the rendered package script. The installer may prompt for administrator authorization; custom taps need the normal Homebrew trust flow.

## 3. Firefox

After installation verify the library:
```sh
ls -l /Library/Libpkcs11-dnie/lib/libpkcs11-dnie.so
```

In Firefox, open `about:preferences#privacy`, locate Security Devices, and load the above module as DNIe. If a module already exists, do not add a duplicate. The included JSON is an optional Firefox enterprise policy example. On a personally managed Mac you can merge its SecurityDevices entry into Firefox's existing policy file at `Firefox.app/Contents/Resources/distribution/policies.json` and check `about:policies` after restarting. Avoid overwriting an existing policy, modifying an employer-managed Firefox installation, or changing the app bundle without approval; browser updates may replace it. The example is not applied automatically.

If you only need authentication, OpenSC also provides a PKCS#11 module. You can try it instead of the official middleware by checking `find -L "$(brew --prefix opensc)/lib" -name 'opensc-pkcs11.so'` and loading the detected stable path in Firefox. Do not configure both modules simultaneously unless needed; full DNIe authentication and signing still need testing.

## 4. Test
```sh
opensc-tool --list-readers
opensc-tool --atr
opensc-tool --name
pkcs15-tool --list-certificates
```

Test web authentication with a renewed certificate and signature separately with AutoFirma. If the optional ACS driver changes PC/SC behavior, reboot and test again. Do not share PINs or personally identifying certificate output.

## Upstream references
- https://formulae.brew.sh/formula/opensc
- https://formulae.brew.sh/cask/autofirma
- https://www.dnielectronico.es/PortalDNIe/PRF1_Cons02.action?pag=REF_1113
- https://www.acs.com.hk/en/driver/302/
- https://acsccid.sourceforge.io/
- https://docs.brew.sh/Cask-Cookbook
- https://www.chezmoi.io/user-guide/advanced/install-packages-declaratively/
- https://firefox-admin-docs.mozilla.org/reference/policies/securitydevices/
