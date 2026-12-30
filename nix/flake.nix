{
  description = "Prebuilt Sha1 fonts for NixOS";

  outputs =
    { self }:
    let
      mkPackage =
        pkgs:
        pkgs.runCommand "sha1-fonts"
          {
            meta.license = pkgs.lib.licenses.ofl;
          }
          ''
            mkdir -p "$out/share/fonts/opentype" "$out/share/doc/sha1-fonts"
            ln -s ${./.}/*.otf "$out/share/fonts/opentype/"
            ln -s ${./OFL.txt} "$out/share/doc/sha1-fonts/OFL.txt"
          '';
    in
    {
      overlays.default = final: _prev: {
        sha1-fonts = mkPackage final;
      };

      nixosModules.default =
        {
          config,
          lib,
          pkgs,
          ...
        }:
        let
          cfg = config.fonts.sha1;
          package = mkPackage pkgs;
        in
        {
          options.fonts.sha1 = {
            enable = lib.mkEnableOption "prebuilt Sha1 fonts";
            setDefault = lib.mkEnableOption "Sha1 fonts as Fontconfig defaults";
          };

          config = lib.mkIf cfg.enable {
            fonts.packages = [ package ];
            fonts.fontconfig.defaultFonts = lib.mkIf cfg.setDefault {
              sansSerif = lib.mkDefault [ "Sha1 Sans" ];
              monospace = lib.mkDefault [ "Sha1 Terminal" ];
              serif = lib.mkDefault [ "Sha1 Serif" ];
            };
          };
        };
    };
}
