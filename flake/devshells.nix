{
  inputs,
  lib,
  ...
}: let
  customLib = import (inputs.infra-nixCfg + "/lib/custom.nix") {inherit (inputs.nixpkgs) lib;};
in {
  imports = [inputs.devshell.flakeModule];

  perSystem = {
    pkgs,
    config,
    cvTexlive,
    ...
  }: let
    # Generated from resume.nix when present, else the raw cv-data input.
    cvData = config.packages.cv-data;
  in {
    devshells.default = {
      # Tell Playwright where Chromium lives in the Nix store and stop it
      # from trying to download its own browser at runtime.
      env = [
        {
          name = "PLAYWRIGHT_BROWSERS_PATH";
          value = "${pkgs.playwright-driver.browsers}";
        }
        {
          name = "PLAYWRIGHT_SKIP_VALIDATE_HOST_REQUIREMENTS";
          value = "true";
        }
        {
          name = "CV_DATA_DIR";
          value = "${cvData}";
        }
      ];
      devshell = rec {
        name = "CV-nixCfg";
        motd = "{202}Welcome to {91}${name} {202}devshell!{reset} \n $(menu)";
        startup = {
          git-hooks.text = ''
            ${config.pre-commit.installationScript}
          '';
          # Symlink the (generated) cv-data tex/ into tex/cv-data so LaTeX
          # \input{cv-data/header} etc. resolve without absolute paths.
          link-cv-data.text = ''
            ln -sfn "${cvData}/tex" "$PRJ_ROOT/tex/cv-data"
          '';
        };
        packages = lib.attrsets.attrValues {
          inherit
            (pkgs)
            ### LSPs & Formatters
            ## Nix
            nixd
            alejandra
            ### XML tools (xmllint for schema validation of cv.xml)
            libxml2
            ;
          ## AI context
          apm = customLib.mkUvxBin pkgs "apm" "--from apm-cli apm";
          ### Python + Playwright for europass/build.py
          python = pkgs.python3.withPackages (ps: [ps.playwright]);
          ### LaTeX (shared with packages.cv-pdf, see flake/cv-data.nix)
          texlive = cvTexlive;
        };
      };
    };
  };
}
