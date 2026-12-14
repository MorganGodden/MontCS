// The MontCS window. It starts the engine (app.py, frozen in releases), tells the page where it answers, and stops
// it by closing its stdin: the engine then finishes a running job, which puts the user's CS2 settings back, and exits.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::io::{BufRead, BufReader};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;

use serde_json::{json, Value};
use tauri::{AppHandle, Emitter, Manager, RunEvent};
use tauri_plugin_dialog::DialogExt;

#[derive(Default)]
struct Engine {
    child: Mutex<Option<Child>>,
    ready: Mutex<Option<Value>>, // {url, token} once it has said so
    quitting: AtomicBool,
}

/// Where the user's demos, clips and videos live. In development: the checkout's data/, as before.
fn data_dir(app: &AppHandle) -> Result<PathBuf, String> {
    if cfg!(debug_assertions) {
        return Ok(PathBuf::from(concat!(env!("CARGO_MANIFEST_DIR"), "/../data")));
    }
    // its own folder: the app data folder also holds the webview's storage and caches
    Ok(app.path().app_data_dir().map_err(|e| e.to_string())?.join("library"))
}

fn start_engine(app: &AppHandle) -> Result<Child, String> {
    let mut command = if cfg!(debug_assertions) {
        let root = concat!(env!("CARGO_MANIFEST_DIR"), "/..");
        let mut command = Command::new(format!("{root}/.venv/bin/python"));
        command.arg(format!("{root}/app.py"));
        command
    } else {
        // bundle.linux.*.files puts it here: inside the AppImage when run as one ($APPDIR), else the deb's place
        let root = PathBuf::from(std::env::var("APPDIR").unwrap_or_else(|_| "/".into()));
        Command::new(root.join("usr/share/montcs/engine/montcs-engine"))
    };
    // The server's address is baked in by the release build (CI sets MONTCS_SERVER); in development it comes from the shell.
    if let Some(server) = option_env!("MONTCS_SERVER") {
        command.env("MONTCS_SERVER", server);
    }
    command
        .env("MONTCS_DATA", data_dir(app)?)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| format!("Could not start the engine: {e}"))
}

/// Reads the engine's READY line, then passes everything else it prints on to the log.
fn watch_engine(app: AppHandle, mut child: Child) {
    let stdout = child.stdout.take().expect("piped stdout");
    let stderr = child.stderr.take().expect("piped stderr");
    app.state::<Engine>().child.lock().unwrap().replace(child);
    std::thread::spawn(move || {
        for line in BufReader::new(stderr).lines().map_while(Result::ok) {
            log::info!(target: "engine", "{line}");
        }
    });
    std::thread::spawn(move || {
        let mut lines = BufReader::new(stdout).lines().map_while(Result::ok);
        match lines.next().map(|line| serde_json::from_str::<Value>(&line)) {
            Some(Ok(ready)) if ready["ready"] == true => {
                let found = json!({"url": format!("http://127.0.0.1:{}", ready["port"]), "token": ready["token"]});
                app.state::<Engine>().ready.lock().unwrap().replace(found);
            }
            other => log::error!(target: "engine", "no READY line: {other:?}"),
        }
        for line in lines {
            log::info!(target: "engine", "{line}");
        }
        // stdout closed: the engine has stopped
        if !app.state::<Engine>().quitting.load(Ordering::SeqCst) {
            log::error!(target: "engine", "stopped unexpectedly");
            let _ = app.emit("engine-exit", ());
        }
    });
}

/// Where the engine answers and its token, once it is ready.
#[tauri::command]
async fn engine(state: tauri::State<'_, Engine>) -> Result<Value, String> {
    for _ in 0..1200 {
        if let Some(found) = state.ready.lock().unwrap().clone() {
            return Ok(found);
        }
        let gone = match state.child.lock().unwrap().as_mut() {
            Some(child) => !matches!(child.try_wait(), Ok(None)),
            None => true,
        };
        if gone {
            return Err("The engine could not start. Is MontCS already running?".into());
        }
        tokio::time::sleep(std::time::Duration::from_millis(50)).await;
    }
    Err("The engine took more than a minute to start.".into())
}

/// Asks where to save a finished video, then copies it there. False when the person cancels.
#[tauri::command]
async fn save_video(app: AppHandle, name: String) -> Result<bool, String> {
    // Only a plain file name from the videos folder: the page must not be able to read anything else.
    let plain = name.ends_with(".mp4") && !name.starts_with('.') && !name.contains(['/', '\\', '\0']);
    let source = data_dir(&app)?.join("out").join(&name);
    if !plain || !source.is_file() {
        return Err("That video is not there any more.".into());
    }
    let picked = app.dialog().file().set_file_name(&name).add_filter("Video", &["mp4"]).blocking_save_file();
    let Some(target) = picked else { return Ok(false) };
    let target = target.into_path().map_err(|e| e.to_string())?;
    std::fs::copy(&source, &target).map_err(|e| format!("Could not save the video: {e}"))?;
    Ok(true)
}

fn main() {
    tauri::Builder::default()
        // first, so a second launch only brings this window forward
        .plugin(tauri_plugin_single_instance::init(|app, _, _| {
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.unminimize();
                let _ = window.set_focus();
            }
        }))
        .plugin(tauri_plugin_log::Builder::new().level(log::LevelFilter::Info).build())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_process::init())
        .manage(Engine::default())
        .invoke_handler(tauri::generate_handler![engine, save_video])
        .setup(|app| {
            // Only builds given the signing key's public half and the update address (by CI, through --config) update.
            if app.config().plugins.0.contains_key("updater") {
                app.handle().plugin(tauri_plugin_updater::Builder::new().build())?;
            }
            let handle = app.handle().clone();
            let child = start_engine(&handle)?;
            watch_engine(handle, child);
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building MontCS")
        .run(|app, event| {
            if let RunEvent::ExitRequested { code, api, .. } = event {
                let state = app.state::<Engine>();
                let Some(mut child) = state.child.lock().unwrap().take() else { return };
                if !matches!(child.try_wait(), Ok(None)) {
                    return; // already gone
                }
                // Wait for the engine: a recording cut short would leave CS2's settings changed.
                // shortcut: the window is gone meanwhile, and a second launch finds nothing to show; a "finishing" window would fix that.
                api.prevent_exit();
                state.quitting.store(true, Ordering::SeqCst);
                for window in app.webview_windows().values() {
                    let _ = window.hide();
                }
                drop(child.stdin.take()); // EOF: the engine's signal to stop
                let app = app.clone();
                std::thread::spawn(move || {
                    let _ = child.wait();
                    if code == Some(tauri::RESTART_EXIT_CODE) {
                        app.restart();
                    } else {
                        app.exit(code.unwrap_or(0));
                    }
                });
            }
        });
}
