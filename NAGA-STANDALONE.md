# Standalone Naga Preview experiment

Build in Steam Deck Desktop Mode:

```bash
flatpak remote-add --user --if-not-exists flathub https://flathub.org/repo/flathub.flatpakrepo
flatpak install --user flathub org.flatpak.Builder
flatpak run org.flatpak.Builder --user --force-clean --disable-rofiles-fuse --install-deps-from=flathub --install build-naga com.nagapreview.NagaPreview.yml
flatpak run com.nagapreview.NagaPreview
```

This manifest does not build EVE, Proton or UMU. It builds pinned native Naga source and bundles the .NET SDK extension for execution. The EVE Flatpak prefix is mounted read-only; if automatic detection fails, select the logs folder manually in Naga's Performance tab. X11/XWayland is required. Game Mode, SDK extension availability, GTK dependencies and build success are unverified. Existing EVE manifests are not used by this build.
