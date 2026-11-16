# Project-local llama.cpp runtime

Copy the existing `llama-server` executable into this directory using `bash scripts/migrate_local_assets.sh` or set it up with `bash scripts/setup_local_runtime.sh`. It is excluded from Git. A copied Homebrew executable may still require Homebrew shared libraries: inspect with `otool -L`. This is project-local organization, not a fully standalone portable binary build.
