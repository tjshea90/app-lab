package lab;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * The other half of TikLive, for a simulated device that holds only one half. Nothing here or in the app reaches TikTok (lab/run.py cuts the app off).
 *   tablet KEY: the installed app is the phone helper; this is the tablet that wakes it, waits on it, breaks its connections and lets it sleep.
 *   phone:      the installed app is the tablet; this is the phone with three made-up lives, whose stream is a small test picture.
 */
public final class TikLivePartner {
    static final String PARTNER = "10.99.0.1";
    static final int HELPER = 8833;
    static final int STREAM = 8834;
    private static final List<Object> HELD = new ArrayList<>();

    private TikLivePartner() {}

    public static void main(String[] args) throws Exception {
        if (args[0].equals("tablet")) {
            tablet(args[1]);
        } else {
            phone();
        }
        System.out.println("HOLDING");
        Thread.sleep(Long.MAX_VALUE);
    }

    private static boolean step(String name, boolean ok, String more) {
        System.out.println("STEP " + (ok ? "ok " : "failed ") + name + (more.isEmpty() ? "" : ": " + more));
        return ok;
    }

    // ------------------------------------------------------------------------------------------- the app is the phone helper

    private static int made;
    private static int failed;

    private static void must(String name, boolean ok, String answer) throws IOException {
        if (!ok) {
            throw new IOException(name + ": " + answer);
        }
    }

    private static void tablet(String key) throws Exception {
        Breaks.orders(() -> {
            String a = ask("/ping", key);
            must("the helper does not answer", a.contains("\"app\":\"tiklive\""), first(a));
            a = ask("/wake?p=0&o=lab1", key);
            must("the helper does not wake", a.contains("\"ok\":true") && !a.contains("asleep"), first(a));
        });
        String a = ask("/wake?p=0&o=lab1", key);
        a = ask("/wait?since=0&o=lab1", key);
        int i = a.indexOf("\"seq\":");
        String seq = i < 0 ? "0" : a.substring(i + 6).replaceAll("[^0-9].*", "");
        step("the helper says where its list of shares stands", i >= 0, first(a));
        String half = "GET /ping HTTP/1.1\r\nHost: phone\r\nX-TL-";
        String wait = "GET /wait?since=" + seq + "&o=lab1 HTTP/1.1\r\nHost: phone\r\nX-TL-Key: " + key + "\r\n\r\n";
        for (String[] when : new String[][] {{"BEFORE_A_WORD", ""}, {"HALF_A_REQUEST", half}, {"WAITING_FOR_THE_ANSWER", wait}}) {
            for (Breaks.How how : Breaks.How.values()) {
                String name = when[0] + " " + how;
                try {
                    SocketChannel c = Breaks.connect(PARTNER, HELPER, 5000);
                    HELD.add(c);
                    if (!when[1].isEmpty()) {
                        c.write(ByteBuffer.wrap(when[1].getBytes(StandardCharsets.US_ASCII)));
                    }
                    Thread.sleep(500);
                    switch (how) {
                        case CLOSE:
                            c.close();
                            break;
                        case RESET:
                            Breaks.reset(c);
                            break;
                        case CLOSE_THEN_RESET:
                            c.socket().shutdownOutput();
                            Thread.sleep(2000);
                            Breaks.reset(c);
                            break;
                        default:
                            break; // silence
                    }
                    made++;
                    System.out.println("CASE ok " + name);
                } catch (IOException e) {
                    failed++;
                    System.out.println("CASE failed " + name + ": " + e);
                }
            }
        }
        a = ask("/sleep?now=1&o=lab1", key);
        step("the helper is told that TikLive closed on the tablet", a.contains("\"ok\":true"), first(a));
        Thread.sleep(3000);
        a = ask("/ping", key);
        step("the helper sleeps", a.contains("\"asleep\":true"), first(a));
        System.out.println("BREAKS made=" + made + " failed=" + failed + " held=" + HELD.size());
    }

    private static String first(String a) {
        int i = a.indexOf("\r\n\r\n");
        String b = i < 0 ? a : a.substring(i + 4);
        return b.length() > 160 ? b.substring(0, 160) : b;
    }

    private static String ask(String path, String key) {
        try (SocketChannel c = Breaks.connect(PARTNER, HELPER, 5000)) {
            c.socket().setSoTimeout(35_000);
            c.write(ByteBuffer.wrap(("GET " + path + " HTTP/1.1\r\nHost: phone\r\nX-TL-Key: " + key + "\r\nConnection: close\r\n\r\n").getBytes(StandardCharsets.US_ASCII)));
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] b = new byte[4096];
            InputStream in = c.socket().getInputStream();
            for (int r; (r = in.read(b)) > 0; ) {
                o.write(b, 0, r);
            }
            return o.toString("UTF-8");
        } catch (IOException e) {
            return "no answer: " + e;
        }
    }

    // ------------------------------------------------------------------------------------------- the app is the tablet

    private static final AtomicInteger STREAMS = new AtomicInteger();
    private static final AtomicInteger BROKEN = new AtomicInteger();
    private static volatile boolean breaking;
    private static volatile long steadySince;
    /** Milliseconds of live that the app has taken so far, over all streams. */
    private static final java.util.concurrent.atomic.AtomicLong PLAYED = new java.util.concurrent.atomic.AtomicLong();

    private static void phone() throws Exception {
        final byte[] clip = Files.readAllBytes(Paths.get("/data/local/tmp/lab/clip.flv"));
        serve(HELPER, TikLivePartner::helper);
        serve(STREAM, c -> stream(c, clip));
        Breaks.orders(() -> {
            long from = PLAYED.get();
            long until = System.nanoTime() + 60_000_000_000L;
            while (PLAYED.get() - from < 6000) {
                must("the app does not play a live", System.nanoTime() < until, STREAMS.get() + " streams asked for, " + (PLAYED.get() - from) + " ms played");
                Thread.sleep(200);
            }
        });
        // The stream that plays now closes, the next one is reset after 8 seconds, the third falls silent; from then on they play for as long as the app wants.
        breaking = true;
        long end = System.nanoTime() + 200_000_000_000L;
        while (System.nanoTime() < end && (steadySince == 0 || System.nanoTime() - steadySince < 15_000_000_000L)) {
            Thread.sleep(500);
        }
        step("the app plays on after three broken streams", steadySince != 0, STREAMS.get() + " streams asked for, " + BROKEN.get() + " broken");
        int n = Math.min(3, BROKEN.get());
        System.out.println("BREAKS made=" + n + " failed=" + (3 - n) + " held=0");
    }

    interface Caller {
        void on(SocketChannel c) throws Exception;
    }

    private static void serve(int port, Caller what) throws IOException {
        final ServerSocketChannel s = ServerSocketChannel.open();
        s.bind(new InetSocketAddress(PARTNER, port), 64);
        daemon(() -> {
            while (true) {
                final SocketChannel c;
                try {
                    c = s.accept();
                } catch (IOException e) {
                    continue;
                }
                daemon(() -> {
                    try {
                        what.on(c);
                    } catch (Exception e) {
                        // that caller is gone
                    }
                    try {
                        c.close();
                    } catch (IOException e) {
                        // closed
                    }
                });
            }
        });
    }

    /** The request line's path; the rest of the head is read and dropped. */
    private static String head(SocketChannel c) throws IOException {
        c.socket().setSoTimeout(6000);
        InputStream in = c.socket().getInputStream();
        StringBuilder b = new StringBuilder();
        for (int r; b.indexOf("\r\n\r\n") < 0 && b.length() < 16384 && (r = in.read()) >= 0; ) {
            b.append((char) r);
        }
        String[] p = b.toString().split(" ", 3);
        return p.length < 2 ? "" : p[1];
    }

    private static void helper(SocketChannel c) throws Exception {
        String path = head(c);
        String p = path.replaceAll("\\?.*", "");
        String body;
        if (p.equals("/ping")) {
            body = "{\"ok\":true,\"app\":\"tiklive\",\"version\":\"stand-in\",\"code\":1,\"check\":false,\"asleep\":false,\"state\":\"awake\",\"signedIn\":false,\"signin\":false,"
                    + "\"locked\":false,\"you\":false,\"batteryExempt\":true}";
        } else if (p.equals("/wake")) {
            body = "{\"ok\":true,\"state\":\"awake\"}";
        } else if (p.equals("/wait")) {
            c.socket().setSoTimeout(25_000);
            try {
                if (path.contains("since=1000") && c.socket().getInputStream().read() < 0) {
                    return; // the app let go
                }
            } catch (java.net.SocketTimeoutException e) {
                // 25 seconds without a share: the ordinary answer
            }
            body = "{\"ok\":true,\"seq\":1000,\"pv\":1}";
        } else if (p.equals("/feed") || p.equals("/related") || p.equals("/picks")) {
            StringBuilder b = new StringBuilder("{\"ok\":true,\"rooms\":[");
            for (int i = 1; i <= 3 && !path.contains("from=3"); i++) {
                b.append(i > 1 ? "," : "").append("{\"id\":\"90000000").append(i).append("\",\"user\":\"madeup").append(i).append("\",\"nick\":\"Made-up live ").append(i)
                        .append("\",\"title\":\"A test picture\",\"viewers\":").append(100 * i).append(",\"status\":2,\"streams\":[{\"q\":\"sd\",\"flv\":\"http://")
                        .append(PARTNER).append(':').append(STREAM).append("/live").append(i).append(".flv\",\"codec\":\"h264\",\"w\":320,\"h\":240,\"br\":300000}]}");
            }
            body = b.append("],\"total\":3,\"busy\":false,\"fresh\":true}").toString();
        } else if (p.equals("/chat")) {
            Thread.sleep(1000);
            body = "{\"ok\":true,\"seq\":0,\"epoch\":0,\"open\":false,\"state\":\"busy\",\"lines\":[]}";
        } else if (p.equals("/room")) {
            body = "{\"ok\":false,\"error\":\"no such live\"}";
        } else {
            body = "{\"ok\":true}";
        }
        byte[] b = body.getBytes(StandardCharsets.UTF_8);
        OutputStream out = c.socket().getOutputStream();
        out.write(("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: " + b.length + "\r\nConnection: close\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
        out.write(b);
        out.flush();
    }

    /** An endless live: the clip's tags again and again, with times that go on, about two seconds ahead of the clock. */
    private static void stream(SocketChannel c, byte[] clip) throws Exception {
        head(c);
        STREAMS.incrementAndGet();
        int kind = 0; // 1 closes, 2 is reset, 3 falls silent, above: plays on
        OutputStream out = c.socket().getOutputStream();
        out.write("HTTP/1.1 200 OK\r\nContent-Type: video/x-flv\r\nConnection: close\r\n\r\n".getBytes(StandardCharsets.US_ASCII));
        out.write(clip, 0, 13); // the file's head and the first back pointer
        long t0 = System.nanoTime();
        long shift = 0;
        long last = 0;
        long sent = 0;
        boolean firstRound = true;
        while (true) {
            for (int i = 13; i + 11 <= clip.length; ) {
                int size = (clip[i + 1] & 255) << 16 | (clip[i + 2] & 255) << 8 | (clip[i + 3] & 255);
                int time = (clip[i + 7] & 255) << 24 | (clip[i + 4] & 255) << 16 | (clip[i + 5] & 255) << 8 | (clip[i + 6] & 255);
                int whole = 11 + size + 4;
                if (i + whole > clip.length) {
                    break;
                }
                boolean setup = clip[i] == 18 || (size > 1 && clip[i + 12] == 0 && (clip[i] == 9 || clip[i] == 8)); // names, and the decoders' settings: once
                if (firstRound || !setup) {
                    long at = shift + time;
                    last = Math.max(last, at);
                    byte[] tag = java.util.Arrays.copyOfRange(clip, i, i + whole);
                    tag[4] = (byte) (at >> 16);
                    tag[5] = (byte) (at >> 8);
                    tag[6] = (byte) at;
                    tag[7] = (byte) (at >> 24);
                    long ahead = at - (System.nanoTime() - t0) / 1_000_000L - 2000;
                    if (ahead > 0) {
                        Thread.sleep(ahead);
                    }
                    out.write(tag);
                    if (at > sent) {
                        PLAYED.addAndGet(at - sent);
                        sent = at;
                    }
                }
                i += whole;
                if (breaking && kind == 0) {
                    kind = BROKEN.get() >= 3 ? 4 : BROKEN.incrementAndGet();
                    if (kind > 3 && steadySince == 0) {
                        steadySince = System.nanoTime();
                    }
                }
                if (kind == 1 || (kind == 2 || kind == 3) && System.nanoTime() - t0 > 8_000_000_000L) {
                    if (kind == 2) {
                        Breaks.reset(c);
                    } else if (kind == 3) {
                        HELD.add(c);
                        Thread.sleep(Long.MAX_VALUE);
                    }
                    return; // the first: closed politely by the caller
                }
            }
            firstRound = false;
            shift = last + 40;
        }
    }

    private static void daemon(Runnable r) {
        Thread t = new Thread(r);
        t.setDaemon(true);
        t.start();
    }
}
