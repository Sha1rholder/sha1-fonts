{
  description = "Sha1 fonts";
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";

  outputs =
    { nixpkgs, ... }:
    let
      inherit (nixpkgs) lib;
      forAllSystems =
        f: lib.genAttrs lib.systems.flakeExposed (system: f nixpkgs.legacyPackages.${system});

    in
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
