{
  description = "Sha1 fonts";
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";

  outputs =
    { nixpkgs, ... }:
    let
      inherit (nixpkgs) lib;
      forAllSystems =
        f: lib.genAttrs lib.systems.flakeExposed (system: f nixpkgs.legacyPackages.${system});

      mkPackage =
        pkgs:
        pkgs.runCommand "sha1-fonts"
          {
            meta = {
              description = "Sha1 Complete fonts";
              license = lib.licenses.ofl;
              platforms = lib.platforms.all;
            };
          }
          ''
            install -Dm644 ${./complete}/*.otf -t "$out/share/fonts/opentype"
            install -Dm644 ${./OFL.txt} "$out/share/doc/sha1-fonts/OFL.txt"
          '';
    in
    # Only the release archive includes prebuilt fonts.
    if builtins.pathExists ./complete then
      {
        packages = forAllSystems (pkgs: {
          default = mkPackage pkgs;
        });
        homeManagerModules.default =
          {
            config,
            lib,
            pkgs,
            ...
          }:
          let
            cfg = config.fonts.sha1;
          in
          {
            options.fonts.sha1 = {
              enable = lib.mkEnableOption "Sha1 Complete fonts";
              setDefault = lib.mkEnableOption "Sha1 as the default sans-serif, monospace and serif fonts";
            };

            config = lib.mkIf cfg.enable {
              home.packages = [ (mkPackage pkgs) ];
              fonts.fontconfig = lib.mkIf cfg.setDefault {
                enable = true;
                defaultFonts = {
                  sansSerif = [ "Sha1 Sans" ];
                  monospace = [ "Sha1 Sans Mono" ];
                  serif = [ "Sha1 Serif" ];
                };
              };
            };
          };
      }
    else
      {
        devShells = forAllSystems (pkgs: {
          default = pkgs.mkShell {
            packages = with pkgs; [
              python315
              uv
              curl
              fontforge
              harfbuzz.dev
              gh
              gitMinimal
              jq
              xz
            ];
            UV_PYTHON = "${pkgs.python315}/bin/python3";
            UV_PYTHON_DOWNLOADS = "never";
          };
        });
      };
}
