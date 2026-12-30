# 使用Nix flake安装

在`/etc/nixos/flake.nix`中引入Release压缩包并启用模块（`my-host`替换为你的主机名）：

```nix
{
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
  inputs.sha1-fonts.url = "https://github.com/Sha1rholder/sha1-fonts/releases/latest/download/sha1-fonts.tar.xz";

  outputs = { nixpkgs, sha1-fonts, ... }: {
    nixosConfigurations.my-host = nixpkgs.lib.nixosSystem {
      modules = [
        ./configuration.nix
        sha1-fonts.nixosModules.default
        {
          fonts.sha1.enable = true;
          fonts.sha1.setDefault = true; # 设为系统默认字体
        }
      ];
    };
  };
}

```
