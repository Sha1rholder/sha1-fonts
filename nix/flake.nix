{
  description = "Prebuilt Sha1 fonts for NixOS";

  outputs = { self }: {
    nixosModules.default =
      {
        config,
        lib,
        pkgs,
        ...
      }:
      let
        cfg = config.fonts.sha1;
        package =
          pkgs.runCommand "sha1-fonts"
            {
              meta.license = lib.licenses.ofl;
            }
            ''
              install -Dm644 ${./complete}/*.otf -t "$out/share/fonts/opentype"
              install -Dm644 ${./OFL.txt} "$out/share/doc/sha1-fonts/OFL.txt"
            '';
      in
      {
        options.fonts.sha1 = {
          enable = lib.mkEnableOption "prebuilt Sha1 fonts";
          setDefault = lib.mkEnableOption "Sha1 fonts as Fontconfig defaults";
        };

        config = lib.mkIf cfg.enable {
          fonts.packages = [ package ];
          fonts.fontconfig.defaultFonts = lib.mkIf cfg.setDefault {
            sansSerif = [ "Sha1 Sans" ];
            monospace = [ "Sha1 Sans Mono" ];
            serif = [ "Sha1 Serif" ];
          };
        };
      };
  };
}
