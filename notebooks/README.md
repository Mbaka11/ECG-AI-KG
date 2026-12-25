# Notebooks

Exploration notebooks. Outputs are **stripped before commit**, so no images from `data/` end up in git.
Run them with the digitiser environment (`data/third_party/venv-digitiser`, see `ml/digitise/README.md`),
which also has Jupyter: `python -m jupyter lab notebooks/`. A GPU makes them faster; they also run on CPU.

| Notebook | What it shows |
|---|---|
| `03_digitiser_walkthrough.ipynb` | The ECG-Digitiser CNN (U-Net): architecture, filters, feature maps, per-pixel probabilities, uncertainty on a page vs a photo, occlusion test. Uses only a public PTB-XL page and a simulated photo. |
| `05_disease_classifier.ipynb` | The disease-pattern classifier (1D CNN, `ml/classify`): labels, patient-safe split, photo format, training, results on PTB-XL fold 10 and on the phone photos. Also runs on Google Colab. |
| `04_phone_photos.ipynb` | 149 real phone photos of the print pack: automatic crop, colour vs grey vs black and white, results per condition, failures. Needs the outputs of `ml/digitise` (see its README, section C). |

Rendered copies (with outputs) can be made with
`python -m jupyter nbconvert --to html --execute <notebook> --output-dir data/notebooks_html` (git-ignored).
