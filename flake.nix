{
  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs =
    inputs@{
      ...
    }:
    inputs.flake-utils.lib.eachDefaultSystem (
      system:
      let
        inherit (inputs.nixpkgs)
          lib
          ;

        pkgs = import inputs.nixpkgs {
          inherit
            system
            ;
        };

        py = pkgs.python312;
        pyPkgs = py.pkgs;
      in
      {
        packages.default = pyPkgs.buildPythonApplication {
          pname = "telebot-bamijt";
          version = "git";

          src = ./.; # current dir
          # in phases u can use
          # $src/file.py or file.py

          propagatedBuildInputs = lib.attrValues {
            inherit (pyPkgs)
              aiogram
              python-telegram-bot
              requests
              pyyaml
              ;
          };

          format = "other";

          installPhase = ''
            mkdir -p $out/bin
            cp $src/bot.py $out/bin/telebot
            chmod +x $out/bin/telebot
          '';

          meta = {
            description = "Telegram bot for БАмИЖТ";
            license = lib.licenses.mit;
            platforms = [ "x86_64-linux" ];
            maintainers = with lib.maintainers; [ azikxz ];
          };
        };
      }
    );
}
