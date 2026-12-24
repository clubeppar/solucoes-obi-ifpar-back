import os
import re
import pathlib
import tempfile
import subprocess
import time
import psutil
import shutil
import sys
import threading

from config import PROJECT_ROOT, settings
from dtos.validate_questions_dto import ValidateQuestionDTO
from errors import ContentNotFound, InvalidField, ServiceUnavailable

ANSWERS_DIR = PROJECT_ROOT / "questions" / "answers"

COMPILE_TIMEOUT = 60  # in seconds
# Submissions judged at the same time; the others wait for a free slot (up to
# QUEUE_TIMEOUT seconds). Without it a burst of submissions would compile and
# run dozens of programs at once in the server's thread pool.
QUEUE_TIMEOUT = 120  # in seconds
_judge_slots = threading.BoundedSemaphore(settings.max_concurrent_submissions)

def is_subtask_folder(name: str) -> bool:
    return bool(re.match(r"^(:?\d+|teste\d+|test\d+)", name))

def is_test_file(name: str) -> bool:
    # better get strapped in
    # why must the names vary so much :(
    # it varies between phases???
    return bool(re.match(r"^(:in\d+|entrada|\d+\.in|\w+\.i\d+|out\d+|saida|\d+\.sol|\w+\.o\d+)", name))

def natural_key(value: str):
    # "2" < "10" instead of "10" < "2"
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", value)]

def extract_id(filename: str) -> str:
    # capture digits
    m = re.search(r"(\d+)", filename)
    if m:
        return m.group(1)
    # no digit, return the filename
    return filename

def pair_tests(tests_path: pathlib.Path) -> list[tuple[pathlib.Path, pathlib.Path]]:
    inputs, outputs = {}, {}
    files = os.listdir(tests_path)

    for file in files:
        if is_test_file(file):
            path = os.path.join(tests_path, file)
            if any(tag in file for tag in ["in", "entrada", ".i"]):
                test_id = extract_id(file)
                inputs[test_id] = pathlib.Path(path)
            elif any(tag in file for tag in ["out", "saida", ".sol", ".o"]):
                test_id = extract_id(file)
                outputs[test_id] = pathlib.Path(path)

    # pair the files
    pairs = []
    for test_id in sorted(inputs.keys(), key=natural_key):
        if test_id in outputs:
            pairs.append((inputs[test_id], outputs[test_id]))
    return pairs

# returns run command and cleanup command
def compile_code(filename: pathlib.Path, file: str) -> tuple[list[str] | None, list, str | None]:
    _, ext = os.path.splitext(filename)
    cmd = None
    tempdir = tempfile.mkdtemp() # store compile artifacts

    compile_error = None

    cleanup = [
        lambda: shutil.rmtree(tempdir, ignore_errors=True)
    ]

    # write the code to a temporary file to pass as the code to run
    codefile, path = tempfile.mkstemp(dir=tempdir)
    os.write(codefile, file.encode())
    os.close(codefile)

    try:
        match ext:
            case ".py":
                # sys.executable: same interpreter as the server ("python" may not exist on linux)
                result = subprocess.run([sys.executable, "-m", "py_compile", path], capture_output=True, text=True, timeout=COMPILE_TIMEOUT)
                if result.returncode != 0:
                    compile_error = (result.stderr.strip() or result.stdout.strip())
                else:
                    cmd = [sys.executable, path]
            case ".js":
                cmd = ["node", path]
            case ".c":
                # compile the file
                exe = os.path.join(tempdir, "a.out")
                result = subprocess.run(["gcc", "-O2", "-static", "-x", "c", path, "-o", exe, "-lm"], capture_output=True, text=True, timeout=COMPILE_TIMEOUT)
                if result.returncode != 0:
                    compile_error = (result.stderr.strip() or result.stdout.strip())
                else:
                    cmd = [exe]
            case ".cpp" | ".c++" | ".cc":
                # compile the file
                exe = os.path.join(tempdir, "a.out")
                result = subprocess.run(["g++", "-std=gnu++20", "-O2", "-static", "-x", "c++", path, "-o", exe], capture_output=True, text=True, timeout=COMPILE_TIMEOUT)
                if result.returncode != 0:
                    compile_error = (result.stderr.strip() or result.stdout.strip())
                else:
                    cmd = [exe]
            case ".java":
                # get class/file name (both must be the same)
                # f-ing javac, have to rename the file
                os.rename(path, pathlib.Path(path).parent / f"{filename.name}")
                path = pathlib.Path(path).parent / f"{filename.name}"
                class_name = filename.stem
                result = subprocess.run(["javac", path], cwd=tempdir, capture_output=True, text=True, timeout=COMPILE_TIMEOUT)
                if result.returncode != 0:
                    compile_error = (result.stderr.strip() or result.stdout.strip())
                else:
                    cmd = ["java", "-cp", tempdir, class_name]
            case _:
                compile_error = "Unsupported file extension."
    except subprocess.TimeoutExpired:
        compile_error = f"Compilation took more than {COMPILE_TIMEOUT} seconds"
    except Exception as e:
        compile_error = str(e)

    return cmd, cleanup, compile_error

MAX_TIME = 5  # in seconds
MAX_MEMORY = 512 * 1024 * 1024  # in bytes
POLL_INTERVAL = 0.010  # in seconds

def normalize_output(text: str) -> str:
    # ignore "\r", trailing spaces of each line and blank lines at the end
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return "\n".join(line.rstrip() for line in lines).strip("\n")

def run_test(command: list[str], inp: pathlib.Path) -> dict:
    """
    Runs ``command`` once with ``inp`` as stdin.

    stdout/stderr go to temporary files instead of pipes: with pipes a program
    that prints more than the pipe buffer (~64KB) blocks until someone reads
    it, which made big outputs look like a TLE.
    """
    has_timeouted = False
    has_exceeded_max_memory = False
    peak_mem = 0

    with inp.open("rb") as inp_file, \
            tempfile.TemporaryFile() as out_file, \
            tempfile.TemporaryFile() as err_file:
        stime = time.perf_counter()
        p = subprocess.Popen(command, stdin=inp_file, stdout=out_file, stderr=err_file)

        try:
            ps_proc = psutil.Process(p.pid)
        except psutil.NoSuchProcess:
            ps_proc = None

        # poll process every POLL_INTERVAL to check it's memory usage
        while p.poll() is None:
            if time.perf_counter() - stime >= MAX_TIME:
                has_timeouted = True
                break
            if ps_proc is not None:
                try:
                    peak_mem = max(peak_mem, ps_proc.memory_info().rss)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
                if peak_mem > MAX_MEMORY:
                    has_exceeded_max_memory = True
                    break
            time.sleep(POLL_INTERVAL)

        if has_timeouted or has_exceeded_max_memory:
            p.kill()  # kill it >:(
        try:
            p.wait(timeout=10)  # wait for it to die
        except subprocess.TimeoutExpired:
            pass

        total_time = time.perf_counter() - stime

        out_file.seek(0)
        err_file.seek(0)
        stdout = out_file.read().decode("utf-8", errors="replace")
        stderr = err_file.read().decode("utf-8", errors="replace")

    return {
        "stdout": stdout.strip(),
        "stderr": stderr.strip(),
        "returncode": p.returncode,
        "timeouted": has_timeouted,
        "memory_exceeded": has_exceeded_max_memory,
        "time": total_time,
        "memory": peak_mem / (1024 * 1024),  # return in MB
    }

def validate_subtask(path: pathlib.Path, command: list[str]):
    # this folder should contain a list of tasks to compare the file against
    # the current code assumes that it goes in the structure past like 2017 idk
    tests = pair_tests(path)
    correct_tests = 0

    #  This variable will be later used as an attribute for results
    tests_attribute = []

    # We'll have five possible integer values indicating the execution status in the "success" attribute
    # All possible results are:
    # 0 -> Error (Outputs do not correspond)
    # 1 -> Success
    # 2 -> TLE (Time Limit exceeded)
    # 3 -> MLE (Memory limit exceeded)
    # 4 -> RTE (Run Time Error)

    for inp, out in tests:
        code_input = inp.read_text(encoding="utf-8", errors="replace")
        expected_output = out.read_text(encoding="utf-8", errors="replace").strip()

        result = {
            "input": code_input,
            "correct_output": expected_output,
            "user_output": "",
            "success": 0,
            "error": "",
            "time": -1,
            "memory": -1,
        }

        try:
            run = run_test(command, inp)
        except Exception as e:
            result["success"] = 4
            result["error"] = f"Could not run the code: {e}"
            tests_attribute.append(result)
            continue

        result["time"] = run["time"]
        result["memory"] = run["memory"]

        if run["timeouted"]:
            result["success"] = 2
        elif run["memory_exceeded"]:
            result["success"] = 3
        elif run["returncode"] != 0:
            # warnings printed to stderr are not errors, only a non-zero exit code is
            result["success"] = 4
            result["user_output"] = run["stdout"]
            result["error"] = run["stderr"] or f"Process exited with code {run['returncode']}"
        else:
            result["user_output"] = run["stdout"]
            if normalize_output(run["stdout"]) == normalize_output(expected_output):
                correct_tests += 1
                result["success"] = 1
            else:
                result["success"] = 0

        tests_attribute.append(result)

    results = {
        "total_tests": len(tests),
        "correct_tests": correct_tests,
        "tests": tests_attribute
    }

    return results


def validate_answers(data: ValidateQuestionDTO):
    year = data.year
    #level = data.level unneeded to get the folder name and path
    phase = data.phase
    name = data.name

    # validate parameters
    if any(re.search(r"[^\w]", e) for e in [year, phase, name]):
        raise InvalidField("Year, phase or name contained an invalid character")

    # re-assemble the folder name from the data
    folder_name = f"{year}_{phase}_{name}"

    folder_path = ANSWERS_DIR / folder_name

    if not os.path.exists(folder_path):
        raise ContentNotFound("Problem answer path not found")

    # answers may be inside a tmp/ folder for some reason
    if os.path.isdir(folder_path / "tmp"):
        folder_path = folder_path / "tmp"

    # unzipped zip may sometimes not have a folder inside it idk
    for folder in os.listdir(folder_path):
        if name in str(folder):
            folder_path = folder_path / folder
    if os.path.isdir(folder_path / folder_name):
        folder_path = folder_path / folder_name
    if os.path.isdir(folder_path / name):
        folder_path = folder_path / name

    # folder path should now contain the sub-task folders

    # fastest way i could think to do this
    subtasks: list[pathlib.Path] = sorted(
        (
            folder_path / path
            for path in os.listdir(folder_path)
            if (folder_path / path).is_dir() and is_subtask_folder(path)
        ),
        key=lambda path: natural_key(path.name),
    )

    correct_subtasks = 0 
    
    response = {
        "user_code": data.file,
        "total_subtasks": len(subtasks),
        "correct_subtasks": correct_subtasks,
        "subtasks": [None for _ in range(len(subtasks))],
        "max_time": float("inf"),
        "max_memory": -1
    }
    # data structure is:
    # response: {
    #   "user_code": string, 
    #   "total_subtasks": int,
    #   "correct_subtasks": int 
    #   "subtasks": [
    #     { # subtask 0 indexed
    #       "total_tests": int
    #       "correct_tests": int 
    #       "tests": [ # also 0 indexed
    #         {
    #         "input": string,
    #         "correct_output": string,
    #         "user_output": string,
    #         "success": int,
    #         "time": float,
    #         "memory": int
    #         }
    #       ]
    #     }
    #   ],
    #   "max_time": float,
    #   "max_memory": int
    # }

    # waits for a free slot: compiling and running are the heavy part
    if not _judge_slots.acquire(timeout=QUEUE_TIMEOUT):
        raise ServiceUnavailable("The server is judging too many submissions, try again in a moment")

    cleanup = []
    try:
        # compile/make the command to run the code properly
        cmd, cleanup, compile_error = compile_code(pathlib.Path(data.filename), data.file)

        if compile_error is not None:
            return {"error": compile_error}, 422

        for i, subtask in enumerate(subtasks):
            response["subtasks"][i] = validate_subtask(subtask, cmd)

            subtask_result = response["subtasks"][i]
            if subtask_result["total_tests"] > 0 and subtask_result["total_tests"] == subtask_result["correct_tests"]:
                correct_subtasks += 1
    finally:
        # temporary files are removed even if a test raised an error
        for command in cleanup:
            if callable(command):
                command()
            else:
                subprocess.call(command)
        _judge_slots.release()

    response["correct_subtasks"] = correct_subtasks

    # add in the max time and max memory
    all_tests = [test for sub in response["subtasks"] for test in sub["tests"]]
    response["max_time"] = max((test["time"] for test in all_tests), default=0)
    response["max_memory"] = max((test["memory"] for test in all_tests), default=0)

    # data gotten, just return it
    return {"data": response}, 200

# test .py
# curl -X POST -H "Content-Type: application/json" -d '{"year":"2019","level":"1","phase":"1","name":"jogo","filename":"jogo.py","file":"n=int(input())+1;print(n*(n+1)//2)"}' http://127.0.0.1:5000/questions/validate
# test .c
# curl -X POST -H "Content-Type: application/json" -d '{"year":"2019","level":"1","phase":"1","name":"jogo","filename":"jogo.c","file":"#include<stdio.h>\nint main() {int n;scanf(\"%d\", &n);printf(\"%d\\n\",(n+1)*(n+2)/2);return 0;}"}' http://127.0.0.1:5000/questions/validate
# test .java
# curl -X POST -H "Content-Type: application/json" -d "{\"year\":\"2019\",\"level\":\"1\",\"phase\":\"1\",\"name\":\"jogo\",\"filename\":\"jogo.java\",\"file\":\"import java.util.Scanner;public class jogo{public static void main(String[] args){Scanner s=new Scanner(System.in);int n=s.nextInt();int r=(n+1)*(n+2)/2;System.out.println(r);s.close();}}\"}" http://127.0.0.1:5000/questions/validate
