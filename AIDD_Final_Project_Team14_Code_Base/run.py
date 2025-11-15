from src import create_app

# Create the Flask app instance using the default config
app = create_app()

if __name__ == '__main__':
    # Use the venv's python to run the app directly
    # Bind to 0.0.0.0 to allow connections from all interfaces
    # Using port 5001 because 5000 is often used by AirPlay on macOS
    app.run(host='0.0.0.0', port=5001, debug=True)
