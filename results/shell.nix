{
  pkgs ? import <nixpkgs> { },
}:
pkgs.mkShell {
  buildInputs = with pkgs; [
    python313
    python313Packages.numpy
    python313Packages.pandas
    python313Packages.pandas-stubs
    python313Packages.matplotlib
  ];
}
