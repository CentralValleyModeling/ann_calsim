[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/dwr-psandhu/ann_calsim/HEAD)
# Python based ANN for CALSIM

This repo uses Python and Keras frameworks to build, train and test a neural network based on the paper. 

Nimal C. Jayasundara, et al. [Artificial Neural Network for Sacramento–San JoaquinDelta Flow–Salinity Relationship for CalSim 3.0](https://ascelibrary.org/doi/10.1061/%28ASCE%29WR.1943-5452.0001192)


## Setup
To try it on the cloud (mybinder.org) simply use [![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/dwr-psandhu/ann_calsim/HEAD). 

To setup a local enviornment, first download miniconda3.

For preprocessing, create an environment based on [preprocess_environment.yml](preprocess_environment.yaml) file
```
conda env create -f preprocess_environment.yml
```

For ANN training, create an environment based on [environment.yml](environment.yml) file
```
conda env create -f environment.yml
```
Next, follow the instructions below to train ANN for 30cm Sea Level Rise Scenario.

## Input Dataset

Download the training dataset for 30cm Sea Level Rise Scenario here:

| Study Scenario | Model      | File |
|------------------|:--------------:|:----------:|
|Existing        |CS3| [1](https://cadwr.box.com/s/5uia874mrcimrjngdm0t4yxajw52xd6e), [2](https://cadwr.box.com/s/km9uo19j3b2rpv3oavzr3gv36pca9u7n), [3](https://cadwr.box.com/s/vqopiss446y04bo4yw60nq7khwks6mfg) |
|Existing        |DSM2| [1](https://cadwr.box.com/s/tmdt6b9qr31h78is7kolylb42wahlaqc), [2](https://cadwr.box.com/s/rr2778cdlad4254isb1kjq0vnemzvgj5) |
|SMSCG        |CS3| [1](https://cadwr.box.com/s/z7io6720qi69bb1xvrtyk3n0g7kb2gce), [2](https://cadwr.box.com/s/xtu3o37ar016mokjq37xvv6d47syba9n), [3](https://cadwr.box.com/s/voaugx36d4kwvvtlcpu2af2y2lybfpjz) |
|SMSCG        |DSM2| [1](https://cadwr.box.com/s/7karo6zz6y0jvfdrcliqlmyyna1fb329), [2](https://cadwr.box.com/s/h8gkuhc1l7slukq9wpjzkvvc6npigqod) |
|PA6K        |CS3| [1](https://cadwr.box.com/s/aa3bp77o6jk40kgr3aty9it0xcbfprty), [2](https://cadwr.box.com/s/q0hgpwtawloeo0whzt4x6dlyeuy9dky4), [3](https://cadwr.box.com/s/t1ra0sazamcmxboxs5b6v355tyt0k4wu) |
|PA6K        |DSM2| [1](https://cadwr.box.com/s/dm47ufdjksyzk5ms1c6iaqlry1an5m0b), [2](https://cadwr.box.com/s/vkl5d8ed0aqwk3rrfdvhktfun029ye4e) |


## Running

The repo contains jupyter notebooks and python code in two files. The starting point for input preprocessing are DSS files from one or mor runs of CALSIM based DSM2 studies.


* Preprocessing. The [preprocessing notebook for 30cm SLR](read_calsim_and_collate_inputs_upd_dcr30cm_x2.ipynb) takes the .dss files and creates input and output csv files
* Training and Testing. The [ANN training notebook](TF_EC_X2_training_DCR30cmSLR.ipynb) uses the csv files and builds, trains, saves and tests the neural network
* Fortran export. After training, select the stations and directories in **Direct FNET export**, then run the last two cells. The first writes station FNETs from their `.h5` models. The second reads the matching `STATION-xyscaler.dump` files and writes `ann.f90` alongside them in `exported_fnets`. Use trusted dumps from the same training run. Neither step overwrites its template.
* The scaling exporter replaces only numeric literals, using the variable names in the module, `calcdaily`, and `calcX2daily`. EC stations share seven input scalers; X2 has its own EXP and SAC overrides but shares the tide scaler with EC. Conflicting shared values at export precision stop the export. For a station subset, unselected output scalers stay unchanged, but changed shared inputs also affect unselected stations using that `ann.f90`.

### Train and report in the GUI

1. Run `python ann_analysis_gui.py` in the training environment. Choose your data folder. On **Study CSVs**, enter one uniquely labeled row per study. Type filenames relative to the data folder or double-click a path to browse. Supply the EC pair if training EC stations and the X2 pair if training `X2_DIS`.
2. On **Stations and training options**, list only the stations you want. To change a row, select it, edit its batch size and maximum epochs, then click **Add / update by name**. For EC, use the station ID without the `_EC` suffix.
3. Select **Train, export and report**, then **Choose report folder and run**. Canceling the folder picker starts nothing. Training pools the listed studies using the GUI's calibration period (1940–2021), with an 80/20 calibration split for early stopping; the reports also evaluate the testing period (1922–1939). Supply daily inputs and targets covering both periods.
4. Watch the GUI log for the station, completed epoch, training loss and validation loss. The terminal also shows Keras `verbose=2` output. Both modes write reports directly into the EC and X2 report folders under the folder you choose. Training also saves models and scaler dumps in `models` and Fortran exports in `exported_fnets` alongside those report folders. Reruns replace files with matching names without clearing unrelated files. Choose a different output folder to keep runs separate. Unmapped stations can still be trained and evaluated.

To skip training and export, choose **Reports from saved models**. Put the trusted `.h5` and matching `-xyscaler.dump` files in the data folder. Reports are written directly under the selected output folder. The [base DCR notebook](TF_EC_X2_training_base_dcr_2025.ipynb) also provides notebook-based evaluation.

## Data Location Note

Required input, output, and post-processed data for this project are available in the following shared folder:

\\cnrastore-bdo\CS_dev\projects\DCR_2025_Surrogate_ANN_Training\TF_Training\Final_Results_QAQC

Please refer to this location for all supporting datasets and results used in post-processing and analysis.



