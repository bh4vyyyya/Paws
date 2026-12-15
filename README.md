# Paws 🐾

<p align="left">
  <img src="paws.png" alt="paws" width="300" />
</p>


<hr>

Paws is a tiny, experimental AI agent that I'm building from scratch to learn how agents work. It's designed to handle small tasks by **reading files, writing files and running commands**, using a simple loop: the model picks a tool, the program runs it and the result goes back to the model.

> **Status:** in development, so expect bugs and changes.

Paws is meant to ask for approval before writing files or running commands. Read each request carefully, and try it only in a safe practice folder or container, with nothing you can't afford to lose.

## Run in One Terminal

Requires Python 3.11+ (no external packages needed):

```bash
python -m paws
```

You can also target a specific practice folder:

```bash
python -m paws --workspace ./sandbox_folder
```

Currently Paws uses an offline mock backend (`MockLLM`) so you can test the full loop (`ready` → `thinking` → `approve?` → `done`) without connecting an API key or local model yet. Try prompts like `list files`, `read README.md`, `write demo`, or `run command`, and use `/help` or `/exit`.

## Run Tests

```bash
python -m unittest discover -s tests -v
```
