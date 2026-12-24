# Digital Saw

Desktop app that plans how to cut rectangular parts out of standard sheets with as little waste as possible. The interface is in Bulgarian.

![Main window](docs/main-window.png)

![Cutting plan](docs/cutting-plan.png)

## Features

- Add, edit and delete parts with material, thickness, size and quantity
- Tries five packing algorithms with several part orders and keeps the best plan
- Plans each material and thickness separately
- Leaves a 10 mm margin at the sheet edge and 10 mm between parts
- Shows every sheet with zoom, pan and part details on hover
- Exports the plan to Google Sheets

## Setup

Needs Python 3.8 or newer with Tkinter (on Ubuntu: `sudo apt install python3-tk`).

```sh
pip install -r requirements.txt
python main.py
```

The available sheet sizes are set in `config.py`.

## Google Sheets export

Create a Google service account with the Sheets and Drive APIs enabled and download its JSON key. The app asks for the key file when you export. Keep the key private and out of the repository.

**Note:** the exported spreadsheet can be opened and edited by anyone who has its link.

## Structure

| Path | Contents |
|---|---|
| `main.py` | Entry point |
| `ui/` | Main window |
| `models/` | Part, placement and sheet |
| `packing/` | Packing algorithms |
| `visualization/` | Cutting plan window |
| `export/` | Google Sheets export |
| `tests/` | Engine tests, run with `python -m pytest` |

## License

[MIT](LICENSE)
