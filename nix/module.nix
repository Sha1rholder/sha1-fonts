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
    home.packages = [ (pkgs.callPackage ./package.nix { }) ];
    fonts.fontconfig = lib.mkIf cfg.setDefault {
      enable = true;
      defaultFonts = {
        sansSerif = [ "Sha1 Sans" ];
        monospace = [ "Sha1 Sans Mono" ];
        serif = [ "Sha1 Serif" ];
      };
    };
  };
}
