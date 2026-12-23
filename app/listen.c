// Bind before the Python interpreter starts. Uvicorn accepts queued
// connections only after the model has completed its startup checks.
#include <arpa/inet.h>
#include <stdio.h>
#include <sys/socket.h>
#include <unistd.h>

int main(void) {
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    int reuse = 1;
    struct sockaddr_in addr = {.sin_family = AF_INET, .sin_port = htons(8080)};
    if (fd < 0 || setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &reuse, sizeof(reuse)) ||
        bind(fd, (struct sockaddr *)&addr, sizeof(addr)) || listen(fd, 128) ||
        dup2(fd, 3) < 0) {
        perror("listen on 8080");
        return 1;
    }
    if (fd != 3) close(fd);
    execlp("python", "python", "-m", "app.serve", "3", (char *)NULL);
    perror("start Python");
    return 1;
}
