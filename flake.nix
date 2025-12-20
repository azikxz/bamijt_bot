{
  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs =
    inputs@{
      self,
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

        pyPkgs = pkgs.python312.pkgs;

        propagatedBuildInputs = lib.attrValues {
          inherit (pyPkgs)
            python-telegram-bot
            requests
            ;
        };
      in
      {
        devShells =
          let
            makeShell =
              additionalPkgs: shellLines:
              pkgs.mkShell {
                packages = [
                  self.packages.${system}.default
                  pkgs.black
                ]
                ++ additionalPkgs
                ++ propagatedBuildInputs;

                shellHook = ''
                  if [ -f "secrets.env" ]; then
                      export $(grep -v '^#' secrets.env | xargs)
                      echo "Секретные переменные загружены!!!"
                  else
                      echo "Файлов с секретами не существует..."
                  fi
                ''
                + shellLines;
              };
          in
          rec {
            default = withoutAutoLaunch;
            withoutAutoLaunch = makeShell [ ] (toString null);
            withAutoLaunch = makeShell [ ] ''
              ${lib.getExe self.packages.${system}.default}
            '';
          };

        packages.default = pyPkgs.buildPythonApplication {
          pname = "telebot-bamijt";
          version = "git";

          src = ./.; # current dir
          # in phases u can use
          # $src/file.py or file.py

          inherit
            propagatedBuildInputs
            ;

          format = "other";

          installPhase = ''
            mkdir -p $out/bin
            cp $src/bot.py $out/bin/telebot
            chmod +x $out/bin/telebot
          '';

          meta = {
            description = "Телеграм ботяра для БАмИЖТ";
            license = lib.licenses.mit;
            platforms = [ "x86_64-linux" ];
            maintainers = with lib.maintainers; [ azikxz ];
          };
        };
      }
    );
}
