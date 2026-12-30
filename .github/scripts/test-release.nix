# Exercise the actual release tarball with the development flake's locked nixpkgs.
let
  inherit (builtins) getFlake;
  root = toString ../..;
  nixpkgs = (getFlake root).inputs.nixpkgs;
  archive = "${root}/Sha1/temp/release/sha1-fonts.tar.xz";
  release = getFlake "tarball+file://${archive}?sha=${builtins.hashFile "sha256" archive}";
  system = builtins.currentSystem;
  pkgs = nixpkgs.legacyPackages.${system};
  evaluate =
    settings:
    (nixpkgs.lib.nixosSystem {
      inherit system;
      modules = [
        release.nixosModules.default
        { fonts.sha1 = settings; }
      ];
    }).config.fonts;
  packages = fonts: builtins.filter (p: p.name == "sha1-fonts") fonts.packages;
  disabled = evaluate { };
  all = evaluate { enable = true; };
  asDefault = evaluate {
    enable = true;
    setDefault = true;
  };
  defaults = fonts: fonts.fontconfig.defaultFonts;
in
assert release.inputs == { };
assert packages disabled == [ ];
assert defaults all == defaults disabled;
assert (defaults asDefault).monospace == [ "Sha1 IDE" ];
assert (defaults asDefault).sansSerif == [ "Sha1 Sans" ];
assert (defaults asDefault).serif == [ "Sha1 Serif" ];
assert packages asDefault == packages all;
pkgs.runCommand "check-sha1-release" { } ''
  package=${builtins.head (packages all)}
  test -f "$package/share/fonts/opentype/Sha1IDE-VariableFont_wdth,wght.otf"
  test -f "$package/share/fonts/opentype/Sha1Terminal-VariableFont_wdth,wght.otf"
  diff -r ${../../Sha1/complete} "$package/share/fonts/opentype"
  cmp ${../../Sha1/OFL.txt} "$package/share/doc/sha1-fonts/OFL.txt"
  touch "$out"
''
