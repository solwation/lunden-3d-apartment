#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

/* Private observation only. Never signal children or groups. Each record is
 * ten native int64 values; the parser must validate magic/length/type first. */
static int receipt_fd = -1;
static volatile sig_atomic_t child_pid = 0;
static volatile sig_atomic_t observed_wait = -1;

static void record_event(int type, int number, const siginfo_t *info) {
    struct timespec now = {0, 0};
    (void)clock_gettime(CLOCK_MONOTONIC, &now);
    int64_t row[10] = {INT64_C(0x4c554e44454e3331), type, getpid(), child_pid,
        number, info ? info->si_pid : 0, info ? info->si_uid : 0,
        info ? info->si_code : 0, observed_wait,
        (int64_t)now.tv_sec * INT64_C(1000000000) + now.tv_nsec};
    /* A short/failed write leaves invalid/incomplete evidence, never success.
     * write/fsync/clock_gettime/getpid are async-signal-safe POSIX operations. */
    ssize_t written = write(receipt_fd, row, sizeof(row));
    if (written != (ssize_t)sizeof(row)) return;
    (void)fsync(receipt_fd);
}

static void incoming(int number, siginfo_t *info, void *context) {
    (void)context;
    record_event(3, number, info);
    /* SA_RESETHAND has already restored default handling. The current signal
     * is blocked during this handler and is delivered after it returns. */
    if (kill(getpid(), number) != 0) _exit(128 + number);
}

int main(int argc, char **argv) {
    if (argc < 4 || argv[2][0] != '-' || argv[2][1] != '-' || argv[2][2] != '\0') {
        fprintf(stderr, "usage: watch FRESH-RECEIPT -- COMMAND [ARG...]\n");
        return 2;
    }
    receipt_fd = open(argv[1], O_WRONLY | O_CREAT | O_EXCL | O_APPEND | O_CLOEXEC, 0600);
    if (receipt_fd < 0) { perror("fresh receipt"); return 2; }
    struct sigaction action = {0};
    action.sa_sigaction = incoming;
    action.sa_flags = SA_SIGINFO | SA_RESETHAND;
    sigemptyset(&action.sa_mask);
    sigaddset(&action.sa_mask, SIGTERM);
    sigaddset(&action.sa_mask, SIGINT);
    if (sigaction(SIGTERM, &action, NULL) || sigaction(SIGINT, &action, NULL)) {
        perror("sigaction"); close(receipt_fd); return 2;
    }
    record_event(1, 0, NULL);
    pid_t pid = fork();
    if (pid < 0) { perror("fork"); close(receipt_fd); return 2; }
    if (pid == 0) {
        struct sigaction defaults = {0};
        defaults.sa_handler = SIG_DFL;
        sigemptyset(&defaults.sa_mask);
        if (sigaction(SIGTERM, &defaults, NULL) || sigaction(SIGINT, &defaults, NULL)) _exit(127);
        close(receipt_fd);
        execvp(argv[3], argv + 3);
        _exit(127);
    }
    child_pid = pid;
    record_event(2, 0, NULL);
    int status;
    pid_t waited;
    do { waited = waitpid(pid, &status, 0); } while (waited < 0 && errno == EINTR);
    if (waited != pid) { perror("waitpid"); close(receipt_fd); return 2; }
    observed_wait = status;
    record_event(4, 0, NULL);
    close(receipt_fd);
    /* This is an ordinary wrapper exit, not the child's kernel wait class. */
    return WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
}
