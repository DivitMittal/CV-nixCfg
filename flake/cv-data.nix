## Canonical CV data pipeline.
##
## The cv-data input may provide `resume.nix` (or `resume.json`): a JSON Resume
## document (https://jsonresume.org/schema). From it we generate the layout the
## rest of the framework consumes:
##
##   packages.cv-data   resume.json + tex/*.tex (moderncv) + europass/cv.xml
##   packages.cv-pdf    tex/cv.tex compiled against the generated sections
##   checks.europass-xsd  generated cv.xml validated against the vendored XSD
##
## Legacy cv-data repos with hand-written tex/ and europass/ are passed through
## unchanged, so existing forks keep working.
{
  inputs,
  lib,
  ...
}: let
  src = inputs.cv-data;
  hasNix = builtins.pathExists (src + "/resume.nix");
  hasJson = builtins.pathExists (src + "/resume.json");
  resume =
    if hasNix
    then import (src + "/resume.nix")
    else if hasJson
    then lib.importJSON (src + "/resume.json")
    else null;
in {
  perSystem = {
    pkgs,
    config,
    ...
  }: let
    resumeJson = pkgs.writeText "resume.json" (builtins.toJSON resume);

    cv-data =
      if resume == null
      then src
      else
        pkgs.runCommand "cv-data" {nativeBuildInputs = [pkgs.python3];} ''
          python3 ${../lib/render.py} ${resumeJson} $out
        '';

    texlive = pkgs.texlive.combine {
      inherit
        (pkgs.texlive)
        scheme-small
        latexmk
        moderncv
        fontawesome5
        geometry
        enumitem
        titlesec
        parskip
        microtype
        lm
        xcolor
        hyperref
        booktabs
        pgf
        etoolbox
        xifthen
        ifmtarg
        ;
    };

    cv-pdf = pkgs.runCommand "cv-pdf" {nativeBuildInputs = [texlive];} ''
      cp ${../tex/cv.tex} cv.tex
      ln -s ${cv-data}/tex cv-data
      export HOME=$TMPDIR
      latexmk -pdf -interaction=nonstopmode -halt-on-error cv.tex
      install -Dm644 cv.pdf $out/cv.pdf
    '';
  in {
    _module.args.cvTexlive = texlive;

    packages = {
      inherit cv-data cv-pdf;
      default = cv-pdf;
    };

    checks.europass-xsd = pkgs.runCommand "europass-xsd" {nativeBuildInputs = [pkgs.libxml2];} ''
      xmllint --noout \
        --schema ${../europass/schema}/v3.4.0/EuropassSchema.xsd \
        ${config.packages.cv-data}/europass/cv.xml
      touch $out
    '';
  };
}
