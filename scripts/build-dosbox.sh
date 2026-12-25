#!/bin/sh
# Build the patched DOSBox 0.74-3 (trace, coverage and C generator hooks).
#   scripts/build-dosbox.sh gen    64-bit, used to record programs and emit C   -> .deps/dosbox-gen
#   scripts/build-dosbox.sh x87    32-bit with the x87 core, the reference      -> .deps/dosbox-x87
# needs: the Debian/Ubuntu dosbox source (apt-get source dosbox, or DOSBOX_SRC=dir), libsdl1.2-dev,
#        libcapstone-dev, autoconf and automake; for x87 also gcc-multilib g++-multilib git and i386 libcapstone (libcapstone-dev:i386).
set -e
CCACHE=; [ -n "${NO_CCACHE:-}" ] || ! command -v ccache >/dev/null || CCACHE="ccache "
cd "$(dirname "$0")/.."; ROOT=$PWD; MODE=${1:-gen}; D=$ROOT/.deps; W=$D/dosbox-src-$MODE; mkdir -p $D
if [ -z "$DOSBOX_SRC" ]; then
  [ -d $D/dosbox-0.74-3 ] || (cd $D && apt-get source -qq dosbox)
  DOSBOX_SRC=$D/dosbox-0.74-3
fi
rm -rf $W; cp -a $DOSBOX_SRC $W; cd $W
patch -p0 < $ROOT/dosbox-genc/core_normal.patch
cp $ROOT/dosbox-genc/genc.inl src/cpu/
# Debian's patches leave configure.ac newer than the generated files, so make would rerun the exact automake that
# made them (aclocal-1.15). Debian itself builds this package with dh-autoreconf: regenerate with the installed tools.
autoreconf -fi
if [ $MODE = x87 ]; then
  S=$D/sdl32
  if [ ! -x $S/inst/bin/sdl-config ]; then
    git clone -q --depth 1 https://github.com/libsdl-org/SDL-1.2.git $S/src
    (cd $S/src && { [ -x configure ] || ./autogen.sh; } && ./configure --host=i686-linux-gnu --prefix=$S/inst --disable-shared \
       --enable-audio --disable-alsa --disable-oss --disable-esd --disable-pulseaudio --disable-arts --disable-nas --enable-dummyaudio \
       --disable-video-x11 --disable-video-fbcon --disable-video-directfb --disable-video-opengl --enable-video-dummy CC="${CCACHE}gcc -m32" && make -j2 && make install)
  fi
  SDL_CONFIG=$S/inst/bin/sdl-config ./configure --host=i686-linux-gnu --disable-opengl --disable-sdltest --disable-alsa-midi \
     CC="${CCACHE}gcc -m32" CXX="${CCACHE}g++ -m32" CXXFLAGS='-O1 -std=gnu++98 -fpermissive' LIBS='-lpthread -lm'
else
  ./configure CXXFLAGS='-O2 -std=gnu++98 -fpermissive'
fi
sed -i '/^LIBS = /s/$/ -lcapstone/' src/Makefile
make -j2
cp src/dosbox $D/dosbox-$MODE
echo "built $D/dosbox-$MODE"
