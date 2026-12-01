# Executive Control and Pupil Size - Trossman 2026

This repository contains the code for a task exploring the effort required to resolve two different forms of executive conflict (the Simon effect and the flanker effect) using pupillometry to measure fluctuations in pupil size as an index of mental effort.

This task is currently in development.


## Requirements

This task is programmed in Python 3.10 using the [KLibs framework](https://github.com/a-hurst/klibs). It has been developed and tested on macOS, but should also work on most Windows or Linux systems.

The task also requires an SR Research EyeLink eye tracker to record pupil data, but can be run and tested without one using a fallback mouse simulation mode.

## Getting Started

### Installation

To install the task, simply download or clone a copy of the code to a folder on your computer. The easiest way is to [download the code as a zip file](https://github.com/KleinLab-Projects/SimonFlanker_Pupil2026/archive/refs/heads/main.zip) and then extract it to a memorable location.

You will also need a recent version of Python 3 installed.


### Running the Experiment

The best way to run the task is using the [uv](https://docs.astral.sh/uv/) tool, which will automatically create a self-contained Python environment for the task and install all the necessary dependencies. If you do not have uv installed already, you can do so by running the following line in a terminal:

```
python -m pip install uv
```

Once installed, simply navigate to the task folder (the one you downloaded in the previous step) in a terminal window and run the following line, replacing `[screensize]` with the diagonal size of your computer screen in inches (e.g. `24` for a 24-inch iMac):

```
uv run klibs run [screensize]
```

This should create a new environment for the task, install all its dependencies, and launch it. The first time you run the task, you will be prompted to create a database and some folders. Simply respond with 'c' and hit Enter both times and the task should open! Once you see the 'klibs' splash screen, press any key to begin the task.

By default, the task collects demographics information immediately after launch. If you just want to test the program out for yourself and skip demographics collection, you can add the `-d` flag to the end of the command to launch the experiment in development mode (e.g. `uv run klibs run 21.5 -d`)


#### Optional Settings

Because this task contains two types of blocks (Simon and flanker), the order of these tasks needs to be counterbalanced across participants. To choose which task order to use, just launch the experiment with the `--condition` or `-c` flag, followed by either `S1` (Simon-first) or `F1` (flanker-first). For example, if you wanted to run a participant in the flanker-first condition on a computer with a 19-inch monitor, you would run 

```
uv run klibs run 19 --condition F1
```

If no condition is manually specified, the experiment program defaults to running the Simon-first condition.

 
### Exporting Data

To export data from the task, simply run

```
uv run klibs export
```

while in the root of the SimonFlanker directory. This will export the trial data for each participant into individual tab-separated text files in the project's `ExpAssets/Data` subfolder.
