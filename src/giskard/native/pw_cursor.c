/* pw_cursor: print where the pointer is, from a ScreenCast stream's cursor metadata.
 *
 * GStreamer's pipewiresrc drops PipeWire's cursor metadata, so the Linux recorder reads it here.
 * Usage: pw_cursor FD NODE   (FD from the portal's OpenPipeWireRemote, NODE from Start)
 * Prints "x y" (stream pixels) each time the position changes, "hidden" when the cursor leaves
 * this stream, and exits when the stream ends. `pw_cursor --selftest` checks the build.
 * Build: cc pw_cursor.c $(pkg-config --cflags --libs libpipewire-0.3) -o pw_cursor
 */
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <unistd.h>

#include <pipewire/pipewire.h>
#include <spa/buffer/meta.h>
#include <spa/param/video/format-utils.h>
#include <spa/pod/builder.h>

#define CURSOR_META_SIZE(w, h) \
    (sizeof(struct spa_meta_cursor) + sizeof(struct spa_meta_bitmap) + (w) * (h) * 4)

struct data {
    struct pw_main_loop *loop;
    struct pw_stream *stream;
    struct spa_hook listener;
    int x, y, state; /* state: 0 unknown, 1 visible, 2 hidden */
};

static void on_process(void *userdata) {
    struct data *d = userdata;
    struct pw_buffer *b = pw_stream_dequeue_buffer(d->stream);
    if (!b) return;
    struct spa_meta_cursor *mc =
        spa_buffer_find_meta_data(b->buffer, SPA_META_Cursor, sizeof(*mc));
    if (mc) {
        if (spa_meta_cursor_is_valid(mc)) {
            int x = mc->position.x, y = mc->position.y;
            if (d->state != 1 || x != d->x || y != d->y) {
                printf("%d %d\n", x, y);
                fflush(stdout);
                d->x = x, d->y = y, d->state = 1;
            }
        } else if (d->state == 1) {
            printf("hidden\n");
            fflush(stdout);
            d->state = 2;
        }
    }
    pw_stream_queue_buffer(d->stream, b);
}

static void on_param_changed(void *userdata, uint32_t id, const struct spa_pod *param) {
    struct data *d = userdata;
    if (param == NULL || id != SPA_PARAM_Format) return;
    uint8_t buf[1024];
    struct spa_pod_builder bld = SPA_POD_BUILDER_INIT(buf, sizeof(buf));
    const struct spa_pod *params[1];
    params[0] = spa_pod_builder_add_object(&bld, SPA_TYPE_OBJECT_ParamMeta, SPA_PARAM_Meta,
        SPA_PARAM_META_type, SPA_POD_Id(SPA_META_Cursor),
        SPA_PARAM_META_size, SPA_POD_CHOICE_RANGE_Int(
            CURSOR_META_SIZE(64, 64), CURSOR_META_SIZE(1, 1), CURSOR_META_SIZE(1024, 1024)));
    pw_stream_update_params(d->stream, params, 1);
}

static void on_state(void *userdata, enum pw_stream_state old, enum pw_stream_state state,
                     const char *error) {
    struct data *d = userdata;
    (void)old;
    if (state == PW_STREAM_STATE_ERROR || state == PW_STREAM_STATE_UNCONNECTED) {
        fprintf(stderr, "pw_cursor: %s\n", error ? error : pw_stream_state_as_string(state));
        pw_main_loop_quit(d->loop);
    } else if (state == PW_STREAM_STATE_STREAMING) {
        fprintf(stderr, "pw_cursor: streaming\n");
    }
}

static const struct pw_stream_events stream_events = {
    PW_VERSION_STREAM_EVENTS,
    .state_changed = on_state,
    .param_changed = on_param_changed,
    .process = on_process,
};

static void on_quit(void *userdata, int signal_number) {
    (void)signal_number;
    pw_main_loop_quit(((struct data *)userdata)->loop);
}

int main(int argc, char *argv[]) {
    /* Die with giskard: without this a crashed or killed parent left us running forever
       (8 strays found on odin, 2026-12-10). The getppid check covers a parent that died first. */
    pid_t parent = getppid();
    prctl(PR_SET_PDEATHSIG, SIGTERM);
    if (getppid() != parent)
        return 0;
    if (argc == 2 && strcmp(argv[1], "--selftest") == 0) {
        pw_init(NULL, NULL);
        printf("pw_cursor ok, libpipewire %s\n", pw_get_library_version());
        return 0;
    }
    if (argc != 3) {
        fprintf(stderr, "usage: pw_cursor FD NODE\n");
        return 2;
    }
    int fd = atoi(argv[1]);
    uint32_t node = (uint32_t)strtoul(argv[2], NULL, 10);
    pw_init(&argc, &argv);

    struct data d = {0};
    d.loop = pw_main_loop_new(NULL);
    pw_loop_add_signal(pw_main_loop_get_loop(d.loop), SIGINT, on_quit, &d);
    pw_loop_add_signal(pw_main_loop_get_loop(d.loop), SIGTERM, on_quit, &d);
    struct pw_context *ctx = pw_context_new(pw_main_loop_get_loop(d.loop), NULL, 0);
    struct pw_core *core = pw_context_connect_fd(ctx, fd, NULL, 0);
    if (!core) {
        fprintf(stderr, "pw_cursor: can't connect to PipeWire on fd %d\n", fd);
        return 1;
    }
    d.stream = pw_stream_new(core, "giskard-cursor",
        pw_properties_new(PW_KEY_MEDIA_TYPE, "Video", PW_KEY_MEDIA_CATEGORY, "Capture",
                          PW_KEY_MEDIA_ROLE, "Screen", NULL));
    pw_stream_add_listener(d.stream, &d.listener, &stream_events, &d);

    uint8_t buf[1024];
    struct spa_pod_builder b = SPA_POD_BUILDER_INIT(buf, sizeof(buf));
    struct spa_rectangle def = SPA_RECTANGLE(1920, 1080), mn = SPA_RECTANGLE(1, 1),
                         mx = SPA_RECTANGLE(16384, 16384);
    struct spa_fraction f_def = SPA_FRACTION(30, 1), f_min = SPA_FRACTION(0, 1),
                        f_max = SPA_FRACTION(1000, 1);
    const struct spa_pod *params[1];
    params[0] = spa_pod_builder_add_object(&b, SPA_TYPE_OBJECT_Format, SPA_PARAM_EnumFormat,
        SPA_FORMAT_mediaType, SPA_POD_Id(SPA_MEDIA_TYPE_video),
        SPA_FORMAT_mediaSubtype, SPA_POD_Id(SPA_MEDIA_SUBTYPE_raw),
        SPA_FORMAT_VIDEO_format, SPA_POD_CHOICE_ENUM_Id(5, SPA_VIDEO_FORMAT_BGRx,
            SPA_VIDEO_FORMAT_BGRx, SPA_VIDEO_FORMAT_RGBx, SPA_VIDEO_FORMAT_BGRA, SPA_VIDEO_FORMAT_RGBA),
        SPA_FORMAT_VIDEO_size, SPA_POD_CHOICE_RANGE_Rectangle(&def, &mn, &mx),
        SPA_FORMAT_VIDEO_framerate, SPA_POD_CHOICE_RANGE_Fraction(&f_def, &f_min, &f_max));
    pw_stream_connect(d.stream, PW_DIRECTION_INPUT, node,
                      PW_STREAM_FLAG_AUTOCONNECT | PW_STREAM_FLAG_MAP_BUFFERS, params, 1);

    pw_main_loop_run(d.loop);

    pw_stream_destroy(d.stream);
    pw_core_disconnect(core);
    pw_context_destroy(ctx);
    pw_main_loop_destroy(d.loop);
    pw_deinit();
    return 0;
}
