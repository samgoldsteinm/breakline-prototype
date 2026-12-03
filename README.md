# Getting the prototype onto an iPhone

1. Unity: `Breakline > Build iPhone Xcode Project` (makes `Builds/iOS`).
2. With a Mac: copy `Builds/iOS` over, run `find . -name '*.sh' -exec chmod +x {} +` and `chmod -R +x Il2CppOutputProject/IL2CPP/build` in it, open `Unity-iPhone.xcodeproj`, choose your team under Signing, plug the phone in, Run.
3. Without a Mac (GitHub's cloud Mac, then TestFlight):
   - `python Tools/ios/pack.py`
   - Make a private GitHub repo with `iphone.yml` in `.github/workflows`. Add the same four secrets the web game's repo has.
   - App Store Connect: register the bundle id `com.breaklinegame.prototype` and create an app for it by hand (the key can't). It is separate from the web app, so neither replaces the other. To use another id, change `BundleId` in `Assets/Breakline/Editor/PhoneBuild.cs`.
   - Make a release `ios-build` with `breakline-ios.zip`, then Actions > iPhone prototype > Run workflow. Leave "upload" off the first time: it proves the project compiles.

No key, team or profile goes in this project.

On the phone: play, then pause (top) > CHECK RULES. Wanted: 8 of 8 golden fights match, about 60 fps, and no heat or restart after ten minutes.
