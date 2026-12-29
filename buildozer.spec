[app]
title = Операция Идеальный ужин
package.name = idealdinner
package.domain = org.kolya
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,txt,mp3,wav,ogg,json,ttf
version = 1.0
requirements = python3==3.11.5,hostpython3==3.11.5,kivy==2.3.0
orientation = portrait
fullscreen = 0
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE
android.api = 33
android.minapi = 21
android.ndk = 25b
android.build_tools = 34.0.0
android.accept_sdk_license = True
android.archs = arm64-v8a, armeabi-v7a
android.allow_backup = True

[buildozer]
log_level = 2
warn_on_root = 1
p4a.branch = release-2024.01.21
icon.filename = %(source.dir)s/icon.png
presplash.filename = %(source.dir)s/presplash.jpg
