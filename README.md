# Nix vs Docker Reproducibility

This repository contains the experiment setup, collected results,
and analysis scripts for a study of reproducibility in distributed
systems using Docker and NixOS Compose.

## Running

The following experiment should be runnable on any Linux PC with virtualisation
support and Nix installed ([Download Nix](https://nixos.org/download/#download-nix)).

1. Build the experiment VM.

    ```sh
    nix build --impure --out-link /tmp/sc-experiment-vm .#nixosConfigurations.vm.config.system.build.vm
    ```

    > `--impure` is required to share the project directory with the VM.
    > `--out-link` sets the build output location (so that it is not in the
    > shared directory).

2. Start the VM and wait for it to open in a new window.

    ```sh
    /tmp/sc-experiment-vm/bin/run-nixos-vm
    ```

3. Inside the VM.

    1. Log in with the username and password *user*.

    2. Enter the experiment environment.

        ```sh
        cd experiment
        nix develop nxc/
        ```

    3. Run the experiment scripts.

        ```sh
        ./scripts/run.sh
        ```

    4. Stop the VM.

        ```sh
        sudo poweroff
        ```

4. The results can be found in a directory called results followed by the date
   and time of the run.

The VM has no persistent storage, which means that the next time it is started
there is no cache or old builds remaining that could affect future results.

## Citation

TODO: Update once submitted/published.

```bibtex
@inproceedings{wincent2027reproducibility,
    author    = {Wincent, Jonatan},
    title     = {Improving the Reproducibility of Distributed
                 Systems Environments and Behaviours with Nix},
    booktitle = {Umeå's 30th Student Conference in Computing
                 Science (USCCS 2027)},
    pages     = {},
    year      = {2027},
    url       = {},
    doi       = {}
}
```

## AI Disclaimer

Some of the scripts in this project were created with AI assisted development.
