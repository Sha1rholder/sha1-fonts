{
  description = "Sha1 Complete fonts";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";

  outputs = { self, nixpkgs }: {
    packages = nixpkgs.lib.genAttrs nixpkgs.lib.systems.flakeExposed (system: {
      default = nixpkgs.legacyPackages.${system}.callPackage ./package.nix { };
    });

    homeManagerModules.default = ./module.nix;
  };
}
