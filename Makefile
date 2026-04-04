.PHONY: install clean build run

# Install Python dependencies
install:
	pip install -r requirements.txt
	pip install pyinstaller

# Run the editor directly
run:
	python3 lisp_editor.py

# Build standalone macOS app
build: clean
	pyinstaller \
		--onedir \
		--windowed \
		--name "LISPRA" \
		--icon LispEditor.icns \
		lisp_editor.py

# Remove all build artifacts
clean:
	rm -rf build/ dist/ __pycache__/ *.spec
