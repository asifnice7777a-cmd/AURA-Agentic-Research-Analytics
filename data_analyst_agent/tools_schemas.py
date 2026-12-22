# tools_schemas.py

"""
Tool schemas for the Groq-compatible Data Analyst Agent.
Adapted from the original Coding Agent lesson.
"""

tools_schemas = [

    {
        "type": "function",
        "function": {
            "name": "execute_code",
            "description": "Execute Python code locally in the data analyst workspace. Use pandas, numpy and matplotlib for data analysis and visualization.",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "Python code to execute."
                    },
                    "language": {
                        "type": "string",
                        "enum": ["python"],
                        "description": "Execution language."
                    }
                },
                "required": ["code"]
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "execute_bash",
            "description": "Execute a Bash command inside the agent workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "Bash command to execute."
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "Maximum execution time in seconds."
                    }
                },
                "required": ["command"]
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "list_directory",
            "description": "List files and directories in the agent workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Directory path relative to the workspace."
                    },
                    "ignore": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Filename patterns to ignore."
                    },
                    "offset": {
                        "type": "integer"
                    },
                    "limit": {
                        "type": "integer"
                    }
                }
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a text file from the agent workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "File path relative to the workspace."
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of characters to read."
                    },
                    "offset": {
                        "type": "integer",
                        "description": "Character offset to start reading from."
                    }
                },
                "required": ["file_path"]
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Create or overwrite a text file inside the agent workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "content": {
                        "type": "string",
                        "description": "Content to write."
                    },
                    "file_path": {
                        "type": "string",
                        "description": "Destination file path relative to the workspace."
                    }
                },
                "required": ["content", "file_path"]
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "replace_in_file",
            "description": "Replace a specific text string in a workspace file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string"
                    },
                    "old_string": {
                        "type": "string"
                    },
                    "new_string": {
                        "type": "string"
                    },
                    "expected_replacements": {
                        "type": "integer"
                    }
                },
                "required": [
                    "file_path",
                    "old_string",
                    "new_string"
                ]
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "search_file_content",
            "description": "Search for text, regex patterns or fuzzy matches inside workspace files.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string"
                    },
                    "include": {
                        "type": "string",
                        "description": "Optional filename pattern, such as *.csv or *.py."
                    },
                    "path": {
                        "type": "string",
                        "description": "Directory to search."
                    },
                    "use_regex": {
                        "type": "boolean"
                    },
                    "fuzzy_threshold": {
                        "type": "integer",
                        "description": "Optional similarity threshold from 0 to 100."
                    },
                    "offset": {
                        "type": "integer"
                    },
                    "limit": {
                        "type": "integer"
                    }
                },
                "required": ["pattern"]
            }
        }
    },

    {
        "type": "function",
        "function": {
            "name": "glob",
            "description": "Find workspace files matching a glob pattern.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "File matching pattern, such as **/*.csv."
                    },
                    "path": {
                        "type": "string"
                    },
                    "ignore": {
                        "type": "array",
                        "items": {"type": "string"}
                    },
                    "offset": {
                        "type": "integer"
                    },
                    "limit": {
                        "type": "integer"
                    }
                },
                "required": ["pattern"]
            }
        }
    }

]
