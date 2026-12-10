#!/usr/bin/env bash
set +euo pipefail

export XDG_DATA_DIRS="${HOME}/.local/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"

# Fix Intel GPU / Wayland black screen in QGroundControl QML/OpenGL
export LIBVA_DRIVER_NAME="fakedriver"
export QSG_RENDER_LOOP="basic"
export LIBGL_DRI3_DISABLE=1

QGC_DIR="$HOME/Applications/qgroundcontrol"
QGC_BIN="$QGC_DIR/AppRun"
QGC_APPIMAGE="$HOME/Applications/QGroundControl.AppImage"

# If extracted version doesn't exist, extract AppImage to bypass FUSE requirement
if [[ ! -x "$QGC_BIN" ]]; then
    if [[ ! -f "$QGC_APPIMAGE" ]]; then
        echo "Downloading QGroundControl.AppImage..."
        mkdir -p "$HOME/Applications"
        wget -q --show-progress -c https://github.com/mavlink/qgroundcontrol/releases/download/v4.4.2/QGroundControl.AppImage -O "$QGC_APPIMAGE"
        chmod +x "$QGC_APPIMAGE"
    fi
    echo "Extracting QGroundControl for direct execution without FUSE..."
    (cd "$HOME/Applications" && "$QGC_APPIMAGE" --appimage-extract && mv squashfs-root qgroundcontrol)
fi

echo "Launching QGroundControl in a standalone application window..."
exec "$QGC_BIN" "$@"
