import runpy


module = runpy.run_path(
    "app.py"
)

app = module["app"]