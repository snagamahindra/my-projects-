"""MYTHICAL BIRD - launcher.   python main.py [--safe-mode] [--windowed] [--reset-settings] [--version] [--help]"""
import sys


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    from mythicalbird import config, release
    args = release.parse_args(argv)
    if args["version"]:
        print(f"Mythical Bird {release.VERSION} ({release.edition_label()})")
        return 0
    if args["help"] or args["unknown"]:
        if args["unknown"]:
            print("Unknown option(s):", " ".join(args["unknown"]))
        print(release.HELP)
        return 0 if args["help"] else 2

    settings = None
    try:
        if args["reset"]:
            (config.data_dir() / "settings.json").unlink(missing_ok=True)
        settings = config.Settings.load()
        if args["safe"]:
            release.apply_safe_mode(settings)
        if args["windowed"]:
            settings.values["fullscreen"] = False
        release.log(f"Starting {release.VERSION} ({release.edition_label()})" + ("  [safe mode]" if args["safe"] else ""))

        # Window/graphics options must be known before the window opens.
        from panda3d.core import loadPrcFileData
        w, h = settings["resolution"]
        msaa = int(settings["msaa"])
        title = f"Mythical Bird {release.VERSION}" + (" - Unlocked Edition" if config.unlocked() else "")
        loadPrcFileData("", "\n".join([
            f"window-title {title}",
            f"win-size {int(w)} {int(h)}",
            f"fullscreen {1 if settings['fullscreen'] else 0}",
            f"sync-video {1 if settings['vsync'] else 0}",
            f"framebuffer-multisample {1 if msaa else 0}",
            f"multisamples {msaa if msaa else 0}",
            "show-frame-rate-meter 0",
            "gl-check-errors 0",
            "audio-library-name p3openal_audio",
        ]))

        from mythicalbird.game import MythicalBirdApp
        app = MythicalBirdApp(settings)
        try:
            gsg = app.win.getGsg()
            release.maybe_warn_gpu(gsg.getDriverRenderer(), gsg.getDriverVersion())
        except Exception as exc:                              # noqa: BLE001 - diagnostics are best-effort
            release.log(f"GPU info unavailable: {exc!r}")
        app.run()
        release.log("Exited normally")
        return 0
    except SystemExit:
        raise
    except KeyboardInterrupt:
        return 0
    except BaseException:                                     # noqa: BLE001 - last line of defence
        path = release.write_crash_log(settings=settings)
        release.log(f"CRASH - see {path}")
        release.show_error_box(
            "Mythical Bird has stopped",
            f"Sorry - the game hit an unexpected error.\n\nA report was saved to:\n{path}\n\n"
            "Please send that file to the developer. You can also try run_game_safe.bat "
            "(safe graphics settings) or start with --reset-settings.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
