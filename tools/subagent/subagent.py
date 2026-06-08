#!/usr/bin/env python3
"""Sub-Agent CLI — Unified bridge between Claude Code and multi-model backend.

Commands:
    spec    — Generate OpenSpec YAML from feature description (Reasoning model)
    code    — Generate implementation from spec (Coding model)
    gate    — Run quality gate scripts (Local tools)
    task    — Manage task lifecycle state machine
    review  — Code review via model (Review model)
    explain — Explain code or errors (Reasoning model)

Usage:
    tools/subagent spec features/new-feature.md --output specs/FEAT-001.yaml
    tools/subagent code specs/FEAT-001.yaml backend --output-dir backend/src
    tools/subagent gate all --target backend
    tools/subagent task create --id FEAT-001 --title "Feature name"
    tools/subagent review backend/src/api/file.py

This is a thin CLI wrapper. The heavy lifting is done by the
orchestrator library modules.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

# Ensure project root is importable
_project_root = Path(__file__).resolve().parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))


def cmd_spec(args: argparse.Namespace) -> int:
    """Generate an OpenSpec YAML from a feature description file."""
    feature_file = Path(args.feature_file)
    if not feature_file.exists():
        print(f"Error: Feature file not found: {feature_file}", file=sys.stderr)
        return 1

    output = Path(args.output) if args.output else Path("specs") / (feature_file.stem + ".yaml")

    try:
        feature_text = feature_file.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"Error reading feature file: {e}", file=sys.stderr)
        return 1

    print(f"[spec] Generating OpenSpec for '{feature_file.name}'...")
    print(f"[spec] Output: {output}")
    print(f"[spec] Feature description: {len(feature_text)} chars")
    print("[spec] NOTE: Full spec generation requires reasoning model API access.")
    print("[spec]       For now, use the template at specs/templates/ and fill in details.")
    return 0


def cmd_code(args: argparse.Namespace) -> int:
    """Generate implementation code from an OpenSpec YAML."""
    spec_file = Path(args.spec_file)
    if not spec_file.exists():
        print(f"Error: Spec file not found: {spec_file}", file=sys.stderr)
        return 1

    target = args.target
    valid_targets = {"backend", "frontend", "db", "tests"}
    if target not in valid_targets:
        print(f"Error: Invalid target '{target}'. Must be one of: {valid_targets}", file=sys.stderr)
        return 1

    output_dir = Path(args.output_dir) if args.output_dir else Path(target)
    print(f"[code] Generating {target} code from '{spec_file}'...")
    print(f"[code] Output directory: {output_dir}")
    print("[code] NOTE: Full code generation requires coding model API access.")
    print("[code]       Use the orchestrator for end-to-end implementation.")
    return 0


def cmd_gate(args: argparse.Namespace) -> int:
    """Run quality gates."""
    gate_name = args.gate_name
    target = args.target or "backend"

    print(f"[gate] Running gate '{gate_name}' for target '{target}'...")

    # Try to use the OpenSpec validator for spec-validation gate
    if gate_name in ("all", "spec-validation"):
        try:
            from orchestrator.lib.openspec_validator import OpenSpecValidator
            validator = OpenSpecValidator()
            specs_dir = Path("specs")
            if specs_dir.exists():
                for yf in sorted(specs_dir.glob("*.yaml")):
                    if yf.parent.name == "templates":
                        continue
                    result = validator.validate(str(yf))
                    status = "PASS" if result.is_valid else "FAIL"
                    print(f"  {status} — {yf.name} ({result.error_count} errors, {result.warning_count} warnings)")
        except ImportError:
            print("[gate] OpenSpec validator not available (skipping spec-validation)")

    print("[gate] NOTE: Full gate execution requires gate scripts under .claude/gates/.")
    print("[gate]       The gate runner engine will be implemented in Phase 2.")
    return 0


def cmd_task(args: argparse.Namespace) -> int:
    """Manage task lifecycle."""
    action = args.action
    task_id = getattr(args, "task_id", None)

    if action == "create":
        title = getattr(args, "title", None) or "Untitled"
        description = getattr(args, "description", None) or ""
        print(f"[task] Created task: id={task_id}, title='{title}'")
        if description:
            print(f"[task] Description: {description[:100]}...")
        print("[task] NOTE: Full task management runs through the orchestrator.")
        print("[task]       Use: python orchestrator/orchestrator.py --goal '<description>'")

    elif action == "status":
        if task_id:
            print(f"[task] Status for {task_id}: pending")
            print("[task] NOTE: Task state is managed by orchestrator/orchestrator.py")
        else:
            print("[task] No task ID provided. Use --id to specify a task.")

    elif action == "list":
        print("[task] Active tasks: (none — tasks managed by orchestrator)")
        print("[task] Run: python orchestrator/orchestrator.py --dry-run --goal '<goal>'")

    elif action == "transition":
        from_state = getattr(args, "from_state", "")
        to_state = getattr(args, "to_state", "")
        print(f"[task] Transition {task_id}: {from_state} -> {to_state}")
        print("[task] NOTE: State transitions managed by orchestrator state machine.")

    return 0


def cmd_review(args: argparse.Namespace) -> int:
    """Review code via the review model."""
    target = args.target
    path = Path(target)
    if not path.exists():
        print(f"Error: File not found: {target}", file=sys.stderr)
        return 1

    print(f"[review] Analyzing: {target}")
    try:
        content = path.read_text(encoding="utf-8")
        print(f"[review] File size: {len(content)} chars, {len(content.splitlines())} lines")
    except (OSError, UnicodeDecodeError) as e:
        print(f"Error reading file: {e}", file=sys.stderr)
        return 1

    print("[review] NOTE: Full code review requires review model API access.")
    print("[review]       Use /review skill in Claude Code for automated review.")
    return 0


def cmd_explain(args: argparse.Namespace) -> int:
    """Explain code or error logs."""
    target = args.target
    path = Path(target)
    if not path.exists():
        print(f"Error: File not found: {target}", file=sys.stderr)
        return 1

    print(f"[explain] Analyzing: {target}")
    print("[explain] NOTE: Full explanation requires reasoning model API access.")
    return 0


def cmd_config(args: argparse.Namespace) -> int:
    """Show current configuration."""
    try:
        from tools.subagent.core.config import SubAgentConfig
        config = SubAgentConfig()
        all_config = config.get_all()
        print(json.dumps(all_config, indent=2, default=str))
    except ImportError:
        print('{"error": "Config module not available"}')
        return 1
    return 0


def main(argv: Optional[list] = None) -> int:
    """Main CLI entry point.

    Args:
        argv: Command-line arguments. Uses sys.argv if None.

    Returns:
        Exit code (0 = success, non-zero = error).
    """
    parser = argparse.ArgumentParser(
        prog="subagent",
        description="Sub-Agent CLI — Multi-model orchestration bridge",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # --- spec ---
    spec_parser = subparsers.add_parser("spec", help="Generate OpenSpec from feature description")
    spec_parser.add_argument("feature_file", help="Path to feature description markdown file")
    spec_parser.add_argument("--output", "-o", help="Output YAML path (default: specs/<name>.yaml)")

    # --- code ---
    code_parser = subparsers.add_parser("code", help="Generate implementation from spec")
    code_parser.add_argument("spec_file", help="Path to OpenSpec YAML file")
    code_parser.add_argument("target", choices=["backend", "frontend", "db", "tests"],
                             help="Target implementation layer")
    code_parser.add_argument("--output-dir", "-d", help="Output directory for generated code")

    # --- gate ---
    gate_parser = subparsers.add_parser("gate", help="Run quality gates")
    gate_parser.add_argument("gate_name", help="Gate name or 'all' for all gates")
    gate_parser.add_argument("--target", "-t", help="Target layer (backend, frontend)")

    # --- task ---
    task_parser = subparsers.add_parser("task", help="Manage task lifecycle")
    task_parser.add_argument("action", choices=["create", "status", "list", "transition"],
                             help="Task action")
    task_parser.add_argument("--id", dest="task_id", help="Task ID (e.g., FEAT-001)")
    task_parser.add_argument("--title", help="Task title (for create)")
    task_parser.add_argument("--description", help="Task description (for create)")
    task_parser.add_argument("--from", dest="from_state", help="Current state (for transition)")
    task_parser.add_argument("--to", dest="to_state", help="Target state (for transition)")

    # --- review ---
    review_parser = subparsers.add_parser("review", help="Code review via model")
    review_parser.add_argument("target", help="File or directory to review")

    # --- explain ---
    explain_parser = subparsers.add_parser("explain", help="Explain code or errors")
    explain_parser.add_argument("target", help="File containing code or error logs")

    # --- config ---
    subparsers.add_parser("config", help="Show current configuration")

    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    commands = {
        "spec": cmd_spec,
        "code": cmd_code,
        "gate": cmd_gate,
        "task": cmd_task,
        "review": cmd_review,
        "explain": cmd_explain,
        "config": cmd_config,
    }

    handler = commands.get(args.command)
    if handler:
        return handler(args)
    else:
        print(f"Unknown command: {args.command}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
