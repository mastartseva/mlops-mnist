"""Queue early connections while Uvicorn loads the model."""
import socket
import sys

if __name__ == "__main__":
    if sys.argv[1:] == ["3"]:
        listener = socket.socket(fileno=3)
    else:
        listener = socket.create_server(("0.0.0.0", 8080), backlog=128)
    with listener:
        import uvicorn

        config = uvicorn.Config("app.main:app", access_log=False)
        server = uvicorn.Server(config)
        server.run(sockets=[listener])
        if not server.started:
            raise SystemExit(1)
