{ lib, runCommand }:
runCommand "sha1-fonts"
  {
    meta = {
      description = "Sha1 Complete fonts";
      license = lib.licenses.ofl;
      platforms = lib.platforms.all;
    };
  }
  ''
    install -Dm644 ${./fonts}/*.ttf -t "$out/share/fonts/truetype"
    install -Dm644 ${./OFL.txt} "$out/share/doc/sha1-fonts/OFL.txt"
  ''
