/*
 * OASIS SOVEREIGN MICROKERNEL — NATIVE C99 POSIX UDP KERNEL BUFFER BENCHMARK
 * Compares C99 Golden-Ratio (phi^-1) Pacing vs. C99 AWS Decorrelated Jitter
 * over real kernel UDP sockets with bounded SO_RCVBUF (GNU AGPL-3.0).
 */
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define PHI_INV_U64 11400714819323198485ULL
#define PKT_SIZE 256

static inline uint64_t now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

static inline void spin_until_ns(uint64_t target_ns) {
    while (now_ns() < target_ns) {
#if defined(__aarch64__)
        __asm__ volatile("yield" ::: "memory");
#elif defined(__x86_64__)
        __asm__ volatile("pause" ::: "memory");
#endif
    }
}

static int cmp_u64(const void *a, const void *b) {
    uint64_t va = *(const uint64_t *)a;
    uint64_t vb = *(const uint64_t *)b;
    return (va > vb) - (va < vb);
}

static int cmp_dbl(const void *a, const void *b) {
    double va = *(const double *)a;
    double vb = *(const double *)b;
    return (va > vb) - (va < vb);
}

typedef struct {
    int rx_fd;
    int expected_pkts;
    uint64_t t_start_ns;
    volatile int done;
    int received_pkts;
    double *rtts_ms;
} rx_ctx_t;

static void *receiver_thread(void *arg) {
    rx_ctx_t *ctx = (rx_ctx_t *)arg;
    uint8_t buf[512];
    struct timespec req_sleep = {0, 18000}; /* ~18 us service pace per datagram */

    while (!ctx->done) {
        ssize_t n = recvfrom(ctx->rx_fd, buf, sizeof(buf), 0, NULL, NULL);
        if (n >= 16) {
            uint64_t tx_ts = 0;
            memcpy(&tx_ts, buf + 8, sizeof(uint64_t));
            uint64_t rx_ts = now_ns();
            if (ctx->received_pkts < ctx->expected_pkts) {
                ctx->rtts_ms[ctx->received_pkts] = (double)(rx_ts - tx_ts) / 1e6;
                ctx->received_pkts++;
            }
            /* Simula drenaje de servicio realista de aplicación en espacio de usuario */
            nanosleep(&req_sleep, NULL);
        } else {
            struct timespec tiny = {0, 2000};
            nanosleep(&tiny, NULL);
        }
    }
    /* Drenaje residual tras fin de ventana */
    for (int k = 0; k < 50; ++k) {
        ssize_t n = recvfrom(ctx->rx_fd, buf, sizeof(buf), 0, NULL, NULL);
        if (n >= 16 && ctx->received_pkts < ctx->expected_pkts) {
            uint64_t tx_ts = 0;
            memcpy(&tx_ts, buf + 8, sizeof(uint64_t));
            ctx->rtts_ms[ctx->received_pkts] = (double)(now_ns() - tx_ts) / 1e6;
            ctx->received_pkts++;
        } else if (n < 0) {
            break;
        }
    }
    return NULL;
}

static uint64_t xorshift64(uint64_t *state) {
    uint64_t x = *state;
    x ^= x << 13;
    x ^= x >> 7;
    x ^= x << 17;
    *state = x;
    return x;
}

static void run_burst(const char *mode, uint64_t seed, int n_pkts, int rcvbuf_bytes, double window_ms,
                      double *out_p99_ms, double *out_delivery_pct) {
    int rx_fd = socket(AF_INET, SOCK_DGRAM, 0);
    int tx_fd = socket(AF_INET, SOCK_DGRAM, 0);

    setsockopt(rx_fd, SOL_SOCKET, SO_RCVBUF, &rcvbuf_bytes, sizeof(rcvbuf_bytes));
    int flags = fcntl(rx_fd, F_GETFL, 0);
    fcntl(rx_fd, F_SETFL, flags | O_NONBLOCK);

    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    addr.sin_port = 0;
    bind(rx_fd, (struct sockaddr *)&addr, sizeof(addr));

    socklen_t alen = sizeof(addr);
    getsockname(rx_fd, (struct sockaddr *)&addr, &alen);

    uint64_t *offsets_ns = calloc((size_t)n_pkts, sizeof(uint64_t));
    double *rtts_ms = calloc((size_t)n_pkts, sizeof(double));
    uint64_t window_ns = (uint64_t)(window_ms * 1e6);

    if (strcmp(mode, "c99_phi") == 0) {
        uint64_t phase = seed * PHI_INV_U64;
        for (int i = 0; i < n_pkts; ++i) {
            phase += PHI_INV_U64;
            /* Proyección [0, window_ns) mediante multiplicación entera de 64 bits */
            double u = (double)(phase >> 11) / 9007199254740992.0;
            offsets_ns[i] = (uint64_t)(u * (double)window_ns);
        }
    } else {
        /* AWS Decorrelated Jitter nativo en C99 (tiende a ráfagas locales en ventana corta) */
        uint64_t rng = seed ^ 0x9E3779B97F4A7C15ULL;
        uint64_t base_ns = 150000ULL; /* 0.15 ms */
        uint64_t sleep_ns = base_ns;
        for (int i = 0; i < n_pkts; ++i) {
            uint64_t span = sleep_ns * 3ULL;
            if (span > window_ns) span = window_ns;
            uint64_t r = xorshift64(&rng) % (span > base_ns ? (span - base_ns) : 1ULL);
            sleep_ns = base_ns + r;
            if (sleep_ns > window_ns / 3ULL) sleep_ns = base_ns;
            offsets_ns[i] = sleep_ns;
        }
    }
    qsort(offsets_ns, (size_t)n_pkts, sizeof(uint64_t), cmp_u64);

    rx_ctx_t ctx = {
        .rx_fd = rx_fd,
        .expected_pkts = n_pkts,
        .t_start_ns = now_ns(),
        .done = 0,
        .received_pkts = 0,
        .rtts_ms = rtts_ms,
    };
    pthread_t th;
    pthread_create(&th, NULL, receiver_thread, &ctx);

    uint8_t pkt[PKT_SIZE];
    memset(pkt, 0xA5, sizeof(pkt));
    uint64_t t0 = now_ns();

    for (int i = 0; i < n_pkts; ++i) {
        spin_until_ns(t0 + offsets_ns[i]);
        uint64_t seq = (uint64_t)i;
        uint64_t ts = now_ns();
        memcpy(pkt, &seq, sizeof(uint64_t));
        memcpy(pkt + 8, &ts, sizeof(uint64_t));
        sendto(tx_fd, pkt, sizeof(pkt), 0, (struct sockaddr *)&addr, sizeof(addr));
    }

    struct timespec grace = {0, 15000000}; /* 15 ms gracia de recepción */
    nanosleep(&grace, NULL);
    ctx.done = 1;
    pthread_join(th, NULL);

    *out_delivery_pct = 100.0 * (double)ctx.received_pkts / (double)n_pkts;
    if (ctx.received_pkts > 0) {
        qsort(rtts_ms, (size_t)ctx.received_pkts, sizeof(double), cmp_dbl);
        int idx99 = (int)(0.99 * (double)(ctx.received_pkts - 1));
        *out_p99_ms = rtts_ms[idx99];
    } else {
        *out_p99_ms = 999.0;
    }

    free(offsets_ns);
    free(rtts_ms);
    close(tx_fd);
    close(rx_fd);
}

int main(int argc, char **argv) {
    if (argc < 5) {
        fprintf(stderr, "Usage: %s <seed> <n_pkts> <rcvbuf_bytes> <window_ms>\n", argv[0]);
        return 1;
    }
    uint64_t seed = strtoull(argv[1], NULL, 10);
    int n_pkts = atoi(argv[2]);
    int rcvbuf = atoi(argv[3]);
    double win_ms = atof(argv[4]);

    double phi_p99 = 0.0, phi_del = 0.0;
    double aws_p99 = 0.0, aws_del = 0.0;

    if ((seed % 2ULL) == 0ULL) {
        run_burst("c99_aws", seed, n_pkts, rcvbuf, win_ms, &aws_p99, &aws_del);
        run_burst("c99_phi", seed, n_pkts, rcvbuf, win_ms, &phi_p99, &phi_del);
    } else {
        run_burst("c99_phi", seed, n_pkts, rcvbuf, win_ms, &phi_p99, &phi_del);
        run_burst("c99_aws", seed, n_pkts, rcvbuf, win_ms, &aws_p99, &aws_del);
    }

    printf("{\"seed\":%llu,\"phi_p99_ms\":%.4f,\"phi_delivery_pct\":%.2f,\"aws_p99_ms\":%.4f,\"aws_delivery_pct\":%.2f}\n",
           (unsigned long long)seed, phi_p99, phi_del, aws_p99, aws_del);
    return 0;
}
