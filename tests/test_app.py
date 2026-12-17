from pathlib import Path
import json
import pytest

from checkQC.app import App
from checkQC.app import run_new_checkqc


@pytest.fixture
def bcl2fastq_runfolder_path():
    return str(Path(__file__).parent / "resources/bcl2fastq/170726_D00118_0303_BCB1TVANXX/")


@pytest.fixture
def bclconvert_runfolder_path():
    return str(Path(__file__).parent / "resources/bclconvert/200624_A00834_0183_BHMTFYTINY/")


def test_run(bcl2fastq_runfolder_path):
    app = App(runfolder=bcl2fastq_runfolder_path)
    # The test data contains fatal qc errors
    assert app.run() == 1


def test_run_json_mode(bcl2fastq_runfolder_path):
    app = App(runfolder=bcl2fastq_runfolder_path, json_mode=True)
    # The test data contains fatal qc errors
    assert app.run() == 1


def test_run_use_closest_read_length(bcl2fastq_runfolder_path):
    config_file = Path("tests") / "resources/read_length_not_in_config.yaml"
    app = App(
        runfolder=bcl2fastq_runfolder_path,
        config_file=config_file,
        use_closest_read_length=True,
    )
    # The test data contains fatal qc errors
    assert app.run() == 1


def test_run_downgrade_error(bcl2fastq_runfolder_path):
    app = App(
        runfolder=bcl2fastq_runfolder_path,
        downgrade_errors_for="ReadsPerSampleHandler",
    )
    # Test data should not produce fatal qc errors anymore
    assert app.run() == 0


def test_run_new_checkqc(bclconvert_runfolder_path, caplog):
    exit_status, reports = run_new_checkqc(
        None,
        bclconvert_runfolder_path,
        downgrade_errors_for="ReadsPerSampleHandler",
        use_closest_read_length=True,
        demultiplexer="bclconvert",
    )

    expected_data = (
        Path(bclconvert_runfolder_path) / "expected_qc.json").read_text()

    assert exit_status == 1
    assert reports + '\n' == expected_data
    assert "Missing or incorrect BCLConvert setting" in caplog.text


def test_bclconvert_and_bcl2fastq_qc(bclconvert_runfolder_path):
    bclconvert_path = Path(bclconvert_runfolder_path) / "expected_qc.json"
    bcl2fastq_tiny_runfolder = (
        Path(__file__).parent
        / "resources/bcl2fastq/200624_A00834_0183_BHMTFYTINY"
    )
    # bcl2fastq_data format = {'ReadsPerSampleHandler': [{'data': {..,'sample_reads': 1000}},..]}
    bcl2fastq_data = json.loads(
        (bcl2fastq_tiny_runfolder / "expected_qc.json").read_text()
    )
    bcl2fastq_reads_per_sample_data = {
        (result["data"]["lane"], result["data"]["sample_name"]): result["data"]["sample_reads"]
        for result in bcl2fastq_data["ReadsPerSampleHandler"]}
    bcl2fastq_undetermined_percentage_data = {
            result["data"]["lane"]: result["data"]["percentage_undetermined"]
            for result in bcl2fastq_data["UndeterminedPercentageHandler"]}

    # bclconvert_data format = {'lane_reports': {'1': {'reads_per_sample': [{'data': {..,'sample_reads': 1000}},..] }}}
    bclconvert_data = json.loads(bclconvert_path.read_text())
    bclconvert_reads_per_sample_data = {
        (result["data"]["lane"], result["data"]["sample_id"]): result["data"]["sample_reads"]
        for _,lane_data in bclconvert_data["lane_reports"].items()
        for result in lane_data["reads_per_sample"]}
    bclconvert_undetermined_percentage_data = {
        result["data"]["lane"]: result["data"]["percentage_undetermined"]
        for _,lane_data in bclconvert_data["lane_reports"].items()
        for result in lane_data["undetermined_percentage"]}

    assert bcl2fastq_reads_per_sample_data == bclconvert_reads_per_sample_data
    assert bcl2fastq_undetermined_percentage_data == bclconvert_undetermined_percentage_data

