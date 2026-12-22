# tools.py
"""
Local Tools - Data Analyst Agent
Adapted from the original E2B Coding Agent tools.

All filesystem operations are restricted to the local workspace.
"""

import os
import re
import json
import fnmatch
import glob as glob_module
import subprocess

from pathlib import Path
from typing import Any, Optional, List, Dict
from difflib import SequenceMatcher
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO


# ---------------------------------------------------------
# Workspace
# ---------------------------------------------------------

WORKSPACE = Path(__file__).resolve().parent / "workspace"
WORKSPACE.mkdir(parents=True, exist_ok=True)

# Persistent Python namespace between execute_code calls
PYTHON_NAMESPACE = {
    "__name__": "__main__",
}

_chart_counter = 0


# ---------------------------------------------------------
# Exceptions
# ---------------------------------------------------------

class ToolError(Exception):
    """Custom exception for local tool failures."""
    pass


# ---------------------------------------------------------
# Path Security
# ---------------------------------------------------------

def secure_path(requested_path: str = ".") -> str:
    """
    Restrict file operations to the agent workspace.
    Prevent path traversal outside the workspace.
    """

    workspace_real = os.path.realpath(WORKSPACE)

    if not requested_path:
        return workspace_real

    if os.path.isabs(requested_path):
        target_real = os.path.realpath(requested_path)
    else:
        target_real = os.path.realpath(
            os.path.join(workspace_real, requested_path)
        )

    if (
        target_real != workspace_real
        and not target_real.startswith(workspace_real + os.sep)
    ):
        raise ToolError(
            f"Access denied: '{requested_path}' is outside the workspace."
        )

    return target_real


# ---------------------------------------------------------
# Pagination
# ---------------------------------------------------------

def _paginate_results(
    results: List[Any],
    offset: int = 0,
    limit: Optional[int] = 16
) -> Dict[str, Any]:

    total = len(results)
    start = max(0, offset)

    if limit is not None:
        limit = max(0, min(limit, 64))
        end = start + limit
    else:
        end = total

    return {
        "pagination": {
            "total": total,
            "offset": start,
            "limit": limit,
            "has_more": end < total,
        },
        "results": results[start:end],
    }


# ---------------------------------------------------------
# 1. Execute Python Code
# ---------------------------------------------------------

def execute_code(code: str, language: str = "python"):

    """
    Execute Python code locally inside the workspace.

    Maintains a persistent namespace between executions.
    Captures stdout, stderr and matplotlib charts.
    """

    global _chart_counter

    if language.lower() != "python":
        raise ToolError(
            "execute_code supports Python only. "
            "Use execute_bash for shell commands."
        )

    stdout = StringIO()
    stderr = StringIO()

    original_cwd = os.getcwd()
    metadata = {}

    try:
        os.chdir(WORKSPACE)

        with redirect_stdout(stdout), redirect_stderr(stderr):
            exec(code, PYTHON_NAMESPACE)

        output = stdout.getvalue()
        errors = stderr.getvalue()

        # Capture matplotlib charts, if generated
        try:
            import matplotlib.pyplot as plt

            figures = plt.get_fignums()
            images = []

            for figure_number in figures:
                _chart_counter += 1

                image_path = WORKSPACE / (
                    f"analysis_chart_{_chart_counter}.png"
                )

                plt.figure(figure_number).savefig(
                    image_path,
                    bbox_inches="tight",
                    dpi=120
                )

                images.append(str(image_path))

            if images:
                metadata["images"] = images

            plt.close("all")

        except ImportError:
            pass

        return {
            "status": "success",
            "output": output,
            "stderr": errors,
            "workspace": str(WORKSPACE),
        }, metadata

    except Exception as e:

        return {
            "status": "error",
            "error": f"{type(e).__name__}: {str(e)}",
            "output": stdout.getvalue(),
            "stderr": stderr.getvalue(),
        }, metadata

    finally:
        os.chdir(original_cwd)


# ---------------------------------------------------------
# 2. Execute Bash
# ---------------------------------------------------------

def execute_bash(command: str, timeout: int = 30):

    """Execute a Bash command with workspace as working directory."""

    if not command or not command.strip():
        raise ToolError("Bash command cannot be empty.")

    result = subprocess.run(
        command,
        shell=True,
        cwd=str(WORKSPACE),
        capture_output=True,
        text=True,
        timeout=timeout,
    )

    return {
        "status": "success" if result.returncode == 0 else "error",
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


# ---------------------------------------------------------
# 3. List Directory
# ---------------------------------------------------------

def list_directory(
    path: str = ".",
    ignore: Optional[List[str]] = None,
    offset: int = 0,
    limit: Optional[int] = 16
):

    """List directory contents with pagination."""

    path = secure_path(path)

    if not os.path.exists(path):
        raise ToolError(f"Path does not exist: {path}")

    if not os.path.isdir(path):
        raise ToolError(f"Path is not a directory: {path}")

    entries = []

    for item in os.listdir(path):

        if ignore and any(
            fnmatch.fnmatch(item, pattern)
            for pattern in ignore
        ):
            continue

        item_path = os.path.join(path, item)
        stat = os.stat(item_path)

        entries.append({
            "name": item,
            "type": (
                "directory" if os.path.isdir(item_path) else "file"
            ),
            "size": stat.st_size,
            "modified": stat.st_mtime,
        })

    entries.sort(
        key=lambda x: (x["type"] != "directory", x["name"])
    )

    return {
        **_paginate_results(entries, offset, limit),
        "path": path,
    }


# ---------------------------------------------------------
# 4. Read File
# ---------------------------------------------------------

def read_file(
    file_path: str,
    limit: Optional[int] = 16000,
    offset: int = 0
):

    """Read file content with optional offset and character limit."""

    file_path = secure_path(file_path)

    if not os.path.exists(file_path):
        raise ToolError(f"File does not exist: {file_path}")

    if not os.path.isfile(file_path):
        raise ToolError(f"Path is not a file: {file_path}")

    try:
        with open(
            file_path,
            "r",
            encoding="utf-8",
            errors="replace"
        ) as f:

            if offset > 0:
                f.seek(offset)

            content = f.read(limit) if limit else f.read()

        return {
            "content": content,
            "size": len(content),
            "path": file_path,
        }

    except PermissionError:
        raise ToolError(f"Permission denied: {file_path}")


# ---------------------------------------------------------
# 5. Write File
# ---------------------------------------------------------

def write_file(content: str, file_path: str):

    """Write content to a file inside the workspace."""

    file_path = secure_path(file_path)

    try:
        directory = os.path.dirname(file_path)

        if directory:
            os.makedirs(directory, exist_ok=True)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

        file_size = os.path.getsize(file_path)

        return {
            "message": f"Written {file_size} bytes to {file_path}",
            "size": file_size,
            "path": file_path,
        }

    except PermissionError:
        raise ToolError(f"Permission denied: {file_path}")


# ---------------------------------------------------------
# 6. Replace In File
# ---------------------------------------------------------

def replace_in_file(
    file_path: str,
    old_string: str,
    new_string: str,
    expected_replacements: int = 1
):

    """Replace text in a file with validation."""

    file_path = secure_path(file_path)

    if not os.path.exists(file_path):
        raise ToolError(f"File does not exist: {file_path}")

    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    actual_count = content.count(old_string)

    if actual_count != expected_replacements:
        raise ToolError(
            f"Expected {expected_replacements} occurrences, "
            f"found {actual_count}"
        )

    new_content = content.replace(
        old_string,
        new_string,
        expected_replacements
    )

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(new_content)

    return {
        "replacements": expected_replacements,
        "message": f"Replaced {expected_replacements} occurrences",
    }


# ---------------------------------------------------------
# 7. Search File Content
# ---------------------------------------------------------

def search_file_content(
    pattern: str,
    include: Optional[str] = None,
    path: str = ".",
    use_regex: bool = False,
    fuzzy_threshold: Optional[int] = None,
    offset: int = 0,
    limit: Optional[int] = 16
):

    """Search for text inside workspace files."""

    path = secure_path(path)

    if not os.path.isdir(path):
        raise ToolError(f"Path is not a directory: {path}")

    results = []
    total_files_searched = 0

    regex_pattern = None

    if use_regex:
        try:
            regex_pattern = re.compile(pattern, re.IGNORECASE)
        except re.error as e:
            raise ToolError(f"Invalid regex pattern: {e}")

    for root, dirs, files in os.walk(path):

        # Prevent traversal through directory symlinks
        dirs[:] = [
            d for d in dirs
            if os.path.commonpath([
                os.path.realpath(os.path.join(root, d)),
                os.path.realpath(WORKSPACE),
            ]) == os.path.realpath(WORKSPACE)
        ]

        for file in files:

            if include and not fnmatch.fnmatch(file, include):
                continue

            filepath = os.path.join(root, file)

            try:
                if not os.path.isfile(filepath):
                    continue

                total_files_searched += 1

                with open(
                    filepath,
                    "r",
                    encoding="utf-8",
                    errors="ignore"
                ) as f:

                    for line_num, line in enumerate(f, 1):

                        matched = False
                        similarity = None

                        if fuzzy_threshold is not None:
                            similarity = int(
                                SequenceMatcher(
                                    None,
                                    pattern.lower(),
                                    line.lower()
                                ).ratio() * 100
                            )
                            matched = similarity >= fuzzy_threshold

                        elif use_regex:
                            matched = bool(
                                regex_pattern.search(line)
                            )

                        else:
                            matched = pattern.lower() in line.lower()

                        if matched:
                            match_data = {
                                "file": filepath,
                                "line": line_num,
                                "content": line.strip(),
                            }

                            if similarity is not None:
                                match_data["similarity"] = similarity

                            results.append(match_data)

            except (OSError, PermissionError):
                continue

    if fuzzy_threshold is not None:
        results.sort(
            key=lambda x: x["similarity"],
            reverse=True
        )

    return {
        **_paginate_results(results, offset, limit),
        "files_searched": total_files_searched,
    }


# ---------------------------------------------------------
# 8. Glob
# ---------------------------------------------------------

def glob(
    pattern: str,
    path: str = ".",
    ignore: Optional[List[str]] = None,
    offset: int = 0,
    limit: Optional[int] = 16
):

    """Find workspace files matching a glob pattern."""

    path = secure_path(path)

    if not os.path.isdir(path):
        raise ToolError(f"Path is not a directory: {path}")

    if ignore is None:
        ignore = []

        gitignore_path = os.path.join(path, ".gitignore")

        if os.path.isfile(gitignore_path):
            try:
                with open(
                    gitignore_path,
                    "r",
                    encoding="utf-8"
                ) as f:

                    for line in f:
                        line = line.strip()

                        if (
                            line
                            and not line.startswith("#")
                            and not line.startswith("/")
                        ):
                            ignore.append(line.rstrip("/"))

            except OSError:
                ignore = []

    matches = glob_module.glob(
        os.path.join(path, pattern),
        recursive=True
    )

    results = []

    for match in matches:

        abs_path = os.path.realpath(match)

        if (
            abs_path != os.path.realpath(WORKSPACE)
            and not abs_path.startswith(
                os.path.realpath(WORKSPACE) + os.sep
            )
        ):
            continue

        relative_path = os.path.relpath(match, path)

        path_parts = Path(relative_path).parts

        if any(
            fnmatch.fnmatch(part, ignore_pattern)
            or fnmatch.fnmatch(relative_path, ignore_pattern)
            for ignore_pattern in ignore
            for part in path_parts
        ):
            continue

        if os.path.isfile(abs_path):

            stat = os.stat(abs_path)

            results.append({
                "path": abs_path,
                "relative_path": relative_path,
                "size": stat.st_size,
                "modified": stat.st_mtime,
            })

    results.sort(
        key=lambda x: x["modified"],
        reverse=True
    )

    return {
        **_paginate_results(results, offset, limit),
        "pattern": pattern,
    }


# ---------------------------------------------------------
# Tool Registry
# ---------------------------------------------------------

tools = {
    "execute_code": execute_code,
    "execute_bash": execute_bash,
    "list_directory": list_directory,
    "read_file": read_file,
    "write_file": write_file,
    "replace_in_file": replace_in_file,
    "search_file_content": search_file_content,
    "glob": glob,
}


# ---------------------------------------------------------
# Tool Dispatcher
# ---------------------------------------------------------

def execute_tool(
    name: str,
    args: str,
    tools: dict = tools,
    **kwargs
):

    """Parse tool arguments and execute the requested tool."""

    metadata = {}

    try:
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError as error:
                raise ToolError(
                    f"Invalid JSON arguments for {name}: {error}. "
                    f"Raw arguments: {args[:1000]}"
                ) from error

        if not isinstance(args, dict):
            raise ToolError("Tool arguments must be a JSON object.")

        if name not in tools:
            raise ToolError(f"Tool '{name}' does not exist.")

        duplicate_keys = set(args) & set(kwargs)
        if duplicate_keys:
            raise ToolError(
                f"Duplicate tool arguments: {sorted(duplicate_keys)}"
            )

        result = tools[name](**args, **kwargs)

        # execute_code returns (result, metadata)
        if (
            isinstance(result, tuple)
            and len(result) == 2
        ):
            result, metadata = result

    except json.JSONDecodeError as e:
        result = {
            "error": f"{name} failed to parse arguments: {str(e)}"
        }

    except Exception as e:
        result = {
            "error": f"{type(e).__name__}: {str(e)}"
        }

    return result, metadata
