{ pkgs ? import <nixpkgs> { } }:
let
  lib = pkgs.lib;
  python = pkgs.python3.withPackages (ps: [ ps.pygobject3 ]);
in
pkgs.stdenv.mkDerivation {
  pname = "sona-clock-chimes";
  version = "1.0.0";
  src = ./.;
  nativeBuildInputs = [ pkgs.gobject-introspection pkgs.wrapGAppsHook3 pkgs.glib ];
  buildInputs = [ pkgs.gtk3 pkgs.at-spi2-core pkgs.gsettings-desktop-schemas python ];
  dontBuild = true;
  preFixup = ''
    gappsWrapperArgs+=(--suffix PATH : "${lib.makeBinPath [ pkgs.dconf pkgs.dbus pkgs.sox pkgs.ffmpeg-headless ]}:/run/current-system/sw/bin")
  '';
  installPhase = ''
    install -Dm755 sona-clock $out/bin/sona-clock
    install -Dm755 sona-clock-chime $out/bin/sona-clock-chime
    install -Dm755 sona-clock-android-push $out/bin/sona-clock-android-push
  '';
  postFixup = ''
    for f in .sona-clock-wrapped .sona-clock-chime-wrapped .sona-clock-android-push-wrapped; do
      [ -e $out/bin/$f ] && sed -i '1s|.*|#!${python}/bin/python3|' $out/bin/$f
    done
  '';
}
