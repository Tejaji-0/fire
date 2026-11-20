"""Publish measured event-first findings without promoting a research model."""

import json
import hashlib
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main() -> None:
    root=Path("artifacts/event_first_onset")
    gate=json.loads((root / "feasibility.json").read_text())
    evaluation=root / "evaluation.json"
    report=json.loads(evaluation.read_text()) if evaluation.exists() else None
    if report is not None:
        cohort=root / "model_cohort.csv"
        if not gate["training_ready"] or report["support"]!=gate["support"] or not cohort.exists() or hashlib.sha256(cohort.read_bytes()).hexdigest()!=report["cohort_sha256"]:
            raise ValueError("Evaluation does not match the current cohort and support gate; refusing a stale report.")
    readiness={"production_ready":False,"research_model_trained":report is not None,"blockers":["Labels include agricultural/prescribed vegetation fires and are not confirmed wildfire-only incidents.","Validation is event-enriched; the sampled future-year observations are not representative global deployment data.","Reanalysis and retrospectively retrieved imagery do not establish operational issue-time availability.","Independent incident identities, prospective shadow testing, operational calibration and alert-response procedures are missing."],"support":gate["support"]}
    (root / "production_readiness.json").write_text(json.dumps(readiness,indent=2),encoding="utf-8")
    table="| Model | Test average precision | Precision | Recall | False-positive rate |\n| --- | ---: | ---: | ---: | ---: |\n"
    if report:
        for name,values in report["models"].items():
            result=values["test"]
            if result is not None:
                table+=f"| {name} | {result['average_precision']:.4f} | {result['precision']:.4f} | {result['recall']:.4f} | {result['false_positive_rate']:.4f} |\n"
            else:
                table+=f"| {name} | Not estimable | Not estimable | Not estimable | Not estimable |\n"
    else:
        table="No model was trained because the independent training/validation support gate failed."
    test_support=gate["support"]["test"]
    prevalence=test_support["positives"]/test_support["rows"] if test_support["rows"] else 0.0
    interpretation="No performance conclusion can be drawn without an evaluated model."
    poster_finding="No evaluated model"
    if report:
        combined=report["models"]["combined"]["test"]
        weather=report["models"]["weather_only"]["test"]
        if combined is not None and weather is not None:
            comparison="did not exceed" if combined["average_precision"]<=weather["average_precision"] else "exceeded"
            interpretation=(f"Combined-model average precision ({combined['average_precision']:.4f}) {comparison} weather-only average precision ({weather['average_precision']:.4f}) in this selected test sample. "
                f"The combined model's precision was {combined['precision']:.2%}, recall was {combined['recall']:.2%}, and false-positive rate was {combined['false_positive_rate']:.2%}. "
                f"There were only {test_support['positives']} positive cell-dates; these are not certified independent fire incidents. "
                "This experiment does not establish a general hyperspectral benefit. High recall alone is not evidence of a useful warning system.")
            poster_finding=f"Combined precision: {combined['precision']:.1%}\nCombined false-positive rate: {combined['false_positive_rate']:.1%}\nNo established hyperspectral benefit"
    text=f"""# Event-First Hyperspectral Vegetation-Fire Onset Study

## Abstract

This retrospective experiment evaluates measured EMIT reflectance and prior
weather for seven-day observed vegetation-fire onset on 5 km cells. Event-first
metadata matching was used to locate imagery acquired before forecast time.
The retained training set contained {gate['support']['train']['rows']} rows and
the test set contained {test_support['rows']} rows with {test_support['positives']}
positive onsets. {interpretation} The system is a research demonstration, not
an operational forecast or a globally validated wildfire model.

## Status

Research model trained: **{report is not None}**. Production-ready wildfire
prediction: **False**. The 80% precision/80% recall goal is a research target,
not a guaranteed outcome or deployment approval criterion.

## Method

The acquisition strategy was amended from scene-first sampling to event-first
metadata matching after the original sample yielded few positive onsets. A
bounded seeded reservoir of 2023 FIRMS cell-days is screened for a thirty-day
quiet neighborhood. Forecast dates are assigned at deterministic offsets zero
to six days before onset; every outcome is within the next seven days. The quiet
rule is checked before both forecast and observed onset. This predicts an
observed isolated vegetation-fire onset, not a verified ignition timestamp.

EMIT v001 footprint/time metadata are matched before retrieving pixels. Imagery
must precede forecast time and be at most thirty days old. Initial screening
identified 357 metadata matches, not 357 independent or usable fires. Only
matched 5 km EPSG:6933 cells are extracted with measured spectra, native-scale
quality masks and pre-date weather context. No synthetic spectral expansion is
used. Country checks and spectral/vegetation quality filters determine usable
examples.

Each accepted positive requires two quality-passing non-fire controls from the
same image and forecast date. Controls pass local FIRMS quiet-history and future
window checks. Lack of detection is not proof of clear satellite observations.
Groups without two accepted controls are excluded and audited, not padded.

Shared scenes and spatially neighboring onsets within seven days form connected
groups. A deterministic group hash assigns training/validation membership; all
controls stay with their anchor. These groups are proxies, not verified incident
identities. The test uses separately collected 2024 scene observations, excluding
ambiguous nonisolated future fires. The selection is not globally representative
and differs from the event-enriched training/validation sample.

Weather-only, hyperspectral-only and combined Lightning models use train-only
imputation/scaling and spectral PCA. Checkpoints and thresholds use validation
only. A random-forest baseline shares the combined preprocessing. Input features
exclude event IDs, future fire dates, labels and label-derived metadata.

## Actual Support

```json
{json.dumps(gate['support'],indent=2)}
```

## Measured Results

{table}

## Interpretation And Sampling Bias

{interpretation}

The selected test prevalence is {prevalence:.2%}; this is also the constant-score
average-precision baseline. Training and validation instead have two matched
controls per positive. Thresholds selected on those enriched validation data
are not calibrated for natural fire prevalence. These different sampling
schemes limit threshold transfer, precision comparisons and probability claims.
The complete test table is reported without selecting a favorable region or
threshold after inspecting test performance.

These numbers, when available, describe the sampled experiment only. A low
positive-event count yields substantial uncertainty. They cannot establish
worldwide precision, real-world fire probabilities, or readiness for emergency
decisions. No change in software status substitutes for representative and
prospective scientific validation.

## Release Blockers

"""+"\n".join(f"- {reason}" for reason in readiness["blockers"])+"""

## Reproduction

Run the VS Code task **Finish event-first research model**, which depends on
**Extract event-matched EMIT cells**. It reuses complete extraction/control files
and refuses to overwrite an already evaluated model run. Model artifacts,
preprocessing, source cohort hash and the release decision live under
`artifacts/event_first_onset`.

## Sources

- NASA FIRMS: https://firms.modaps.eosdis.nasa.gov/download/
- NASA EMIT reflectance: https://developers.google.com/earth-engine/datasets/catalog/NASA_EMIT_L2A_RFL
- ERA5-Land: https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_DAILY_AGGR
"""
    Path("docs/EVENT_FIRST_ONSET_PAPER.md").write_text(text,encoding="utf-8")
    figure,axes=plt.subplots(1,2,figsize=(16,9))
    figure.suptitle("Event-first hyperspectral fire-onset research",fontsize=24)
    axes[0].axis("off")
    summary="5 km cells | Seven-day forecast window\nMeasured EMIT spectra + pre-date weather\n\n"
    for name,values in gate["support"].items():
        summary+=f"{name.title()}: {values['rows']} rows; {values['positives']} positives\n"
    summary+="\n"+poster_finding+"\n\nRESEARCH ONLY - no operational alerts\n\nVegetation fires are not verified wildfire-only labels.\nSampled evaluation is not worldwide validation."
    axes[0].text(0.02,0.9,summary,va="top",fontsize=15,linespacing=1.7)
    if report:
        for name,values in report["models"].items():
            if values["test"] is not None:
                curve=values["test"]["pr_curve"]
                axes[1].plot(curve["recall"],curve["precision"],label=name)
        axes[1].set(xlabel="Recall",ylabel="Precision",xlim=(0,1),ylim=(0,1),title="Selected future-year test observations")
        axes[1].axhline(prevalence,color="gray",linestyle="--",label=f"Constant-score baseline ({prevalence:.3f})")
        axes[1].legend()
    else:
        axes[1].axis("off")
        axes[1].text(0.1,0.6,"Insufficient independent class support\nNo predictive-performance claim",fontsize=18)
    figure.tight_layout(rect=[0,0,1,0.92])
    figure.savefig(root / "poster.pdf")
    figure.savefig(root / "poster.png",dpi=150)
    plt.close(figure)
    print(json.dumps(readiness,indent=2))


if __name__=="__main__":
    main()