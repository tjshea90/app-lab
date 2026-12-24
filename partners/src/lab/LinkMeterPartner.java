package lab;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

/**
 * The other half of LinkMeter, for a simulated device that holds only one half.
 *   tablet SECRET: the installed app is the phone; this is the paired tablet, and the internet behind the phone.
 *   phone SECRET:  the installed app is the tablet; this is the phone, and another app on the tablet that uses the internet.
 * SECRET is made up. Runs on the device as root (app_process); the addresses exist only there (lab/run.py makes them).
 */
public final class LinkMeterPartner {
    /** Our own private address: the "tablet" calls the app from here, the "phone" listens here. */
    static final String PARTNER = "10.99.0.1";
    /** "Internet" addresses (reserved for documentation, nobody is there). */
    static final String SERVER = "198.51.100.10";
    static final String NOBODY = "198.51.100.66";
    static final String FAR_AWAY = "203.0.113.10";
    static final int CONTROL = 8765;
    static final int RELAY = 8767;
    private static final int BIG = 2_000_000;

    private LinkMeterPartner() {}

    public static void main(String[] args) throws Exception {
        if (args[0].equals("tablet")) {
            tablet(args[1]);
        } else {
            phone(args[1]);
        }
        System.out.println("HOLDING");
        Thread.sleep(Long.MAX_VALUE);
    }

    // ------------------------------------------------------------------------------------------- the protocol (docs/FAST_WIFI.md in LinkMeter)

    static byte[] key(String secret) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
        return Arrays.copyOf(mac.doFinal("linkmeter fast v1".getBytes(StandardCharsets.US_ASCII)), 16);
    }

    static byte[] hello(byte[] key, int cmd, String host, int port) throws IOException {
        ByteBuffer b = ByteBuffer.allocate(27);
        b.put((byte) 'L').put((byte) 'M').put((byte) 'F').put((byte) 1).put(key).put((byte) cmd);
        b.put(InetAddress.getByName(host).getAddress()).putShort((short) port);
        return b.array();
    }

    private static void step(String name, boolean ok, String more) {
        System.out.println("STEP " + (ok ? "ok " : "failed ") + name + (more.isEmpty() ? "" : ": " + more));
    }

    // ------------------------------------------------------------------------------------------- the app is the phone

    private static void tablet(String secret) throws Exception {
        final byte[] key = key(secret);
        try {
            String s = http("GET", "/s", secret);
            step("the phone answers its paired tablet", s.startsWith("HTTP/1.") && s.contains(" 200 "), s.split("\r\n", 2)[0]);
            int i = s.indexOf("\r\n\r\n");
            System.out.println("STATUS " + (i < 0 ? "" : s.substring(i + 4).replace('\n', ' ')));
        } catch (IOException e) {
            step("the phone answers its paired tablet", false, e.toString());
        }
        final ServerSocketChannel server = ServerSocketChannel.open();
        server.socket().setReceiveBufferSize(64 * 1024);
        server.bind(new InetSocketAddress(SERVER, 7443), 64);
        Breaks.Maker m = new Breaks.Maker() {
            private SocketChannel ask(String host, int port) throws IOException {
                SocketChannel c = Breaks.connect(PARTNER, RELAY, 5000);
                c.write(ByteBuffer.wrap(hello(key, 1, host, port)));
                return c;
            }

            @Override
            public Breaks.Pair open() throws Exception {
                Breaks.Pair p = new Breaks.Pair();
                p.near = ask(SERVER, 7443);
                int a = Breaks.read(p.near, 1, 10_000)[0];
                if (a != 0) {
                    throw new IOException("the relay answered " + a);
                }
                server.socket().setSoTimeout(10_000);
                p.far = server.socket().accept().getChannel(); // (the channel's own accept() knows no time limit)
                p.far.socket().setSendBufferSize(64 * 1024);
                return p;
            }

            @Override
            public Breaks.Pair connecting() throws Exception {
                Breaks.Pair p = new Breaks.Pair();
                p.near = ask(NOBODY, 443);
                return p;
            }

            @Override
            public void refused() throws Exception {
                SocketChannel c = ask(SERVER, 9); // nothing listens there
                int a = Breaks.read(c, 1, 10_000)[0];
                c.close();
                if (a != 1) {
                    throw new IOException("a refused connection was answered with " + a);
                }
            }

            @Override
            public boolean nearIsConnected() {
                return true;
            }
        };
        use(m);
        Breaks.all(m);
    }

    /** Ordinary use first: 2 MB each way, whole and unchanged. */
    private static void use(Breaks.Maker m) {
        try {
            final Breaks.Pair p = m.open();
            for (final SocketChannel[] way : new SocketChannel[][] {{p.near, p.far}, {p.far, p.near}}) {
                final byte[] b = new byte[BIG];
                new java.util.Random(7).nextBytes(b);
                Thread t = new Thread(() -> {
                    try {
                        ByteBuffer bb = ByteBuffer.wrap(b);
                        while (bb.hasRemaining()) {
                            way[0].write(bb);
                        }
                    } catch (IOException e) {
                        System.out.println("     " + e);
                    }
                });
                t.start();
                byte[] got = Breaks.read(way[1], BIG, 30_000);
                t.join();
                if (!Arrays.equals(b, got)) {
                    throw new IOException("the bytes that arrived are not the bytes that were sent");
                }
            }
            p.near.close();
            p.far.close();
            step("the app carries 2 MB each way", true, "");
        } catch (Exception e) {
            step("the app carries 2 MB each way", false, e.toString());
        }
    }

    private static String http(String method, String path, String token) throws IOException {
        try (SocketChannel c = Breaks.connect(PARTNER, CONTROL, 5000)) {
            c.socket().setSoTimeout(15_000);
            c.write(ByteBuffer.wrap((method + " " + path + " HTTP/1.0\r\nX-Token: " + token + "\r\n\r\n").getBytes(StandardCharsets.US_ASCII)));
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] b = new byte[4096];
            InputStream in = c.socket().getInputStream();
            for (int r; (r = in.read(b)) > 0; ) {
                o.write(b, 0, r);
            }
            return o.toString("UTF-8");
        }
    }

    // ------------------------------------------------------------------------------------------- the app is the tablet

    /** Far ends that wait for the near end that asked for them, by the port it asked for. */
    private static final Map<Integer, BlockingQueue<SocketChannel>> ASKED = new ConcurrentHashMap<>();
    private static final int NEVER_ANSWERED = 20001;
    private static final int REFUSED = 20002;

    private static void phone(String secret) throws Exception {
        final byte[] key = key(secret);
        control();
        names();
        relay(key);
        // the app looks for its phone by itself; lab/run.py waits for its VPN before it says "go"
        System.out.println("READY");
        while (!new java.io.File("/data/local/tmp/lab/go").exists()) {
            Thread.sleep(200);
        }
        final int[] port = {10000};
        Breaks.Maker m = new Breaks.Maker() {
            @Override
            public Breaks.Pair open() throws Exception {
                int n = ++port[0];
                BlockingQueue<SocketChannel> q = new ArrayBlockingQueue<>(1);
                ASKED.put(n, q);
                Breaks.Pair p = new Breaks.Pair();
                p.near = Breaks.connect(FAR_AWAY, n, 10_000);
                p.far = q.poll(10, TimeUnit.SECONDS);
                if (p.far == null) {
                    throw new IOException("the app did not bring the connection to its phone");
                }
                return p;
            }

            @Override
            public Breaks.Pair connecting() throws Exception {
                Breaks.Pair p = new Breaks.Pair();
                p.near = SocketChannel.open();
                p.near.configureBlocking(false);
                p.near.connect(new InetSocketAddress(FAR_AWAY, NEVER_ANSWERED));
                return p;
            }

            @Override
            public void refused() throws Exception {
                try (SocketChannel c = Breaks.connect(FAR_AWAY, REFUSED, 10_000)) {
                    throw new IOException("a refused connection was opened");
                } catch (java.net.ConnectException e) {
                    // as it should be
                }
            }

            @Override
            public boolean nearIsConnected() {
                return false;
            }
        };
        use(m);
        Breaks.all(m);
    }

    /** The phone's control port: a small, still status (partners/linkmeter-status.json next to this program). */
    private static void control() throws IOException {
        byte[] body = java.nio.file.Files.readAllBytes(java.nio.file.Paths.get("/data/local/tmp/lab/status.json"));
        final ServerSocketChannel s = ServerSocketChannel.open();
        s.bind(new InetSocketAddress(PARTNER, CONTROL), 64);
        daemon(() -> {
            while (true) {
                try (SocketChannel c = s.accept()) {
                    c.socket().setSoTimeout(3000);
                    StringBuilder head = new StringBuilder();
                    InputStream in = c.socket().getInputStream();
                    for (int r; head.indexOf("\r\n\r\n") < 0 && (r = in.read()) >= 0; ) {
                        head.append((char) r);
                    }
                    boolean status = head.indexOf("GET /s ") == 0;
                    byte[] b = status ? body : "not here".getBytes(StandardCharsets.US_ASCII);
                    c.write(ByteBuffer.wrap(("HTTP/1.0 " + (status ? "200 OK" : "404 Not Found") + "\r\nContent-Type: application/json\r\nContent-Length: "
                            + b.length + "\r\n\r\n").getBytes(StandardCharsets.US_ASCII)));
                    c.write(ByteBuffer.wrap(b));
                } catch (IOException e) {
                    // that caller is gone
                }
            }
        });
    }

    /** DNS questions arrive as datagrams on the relay's port: every one is answered with "no such name", at once. */
    private static void names() throws IOException {
        final DatagramSocket u = new DatagramSocket(new InetSocketAddress(PARTNER, RELAY));
        daemon(() -> {
            byte[] b = new byte[65536];
            while (true) {
                try {
                    DatagramPacket p = new DatagramPacket(b, b.length);
                    u.receive(p);
                    int n = p.getLength() - 16; // key 8, flow 2, address 4, port 2, then the question
                    if (n < 12) {
                        continue;
                    }
                    byte[] a = new byte[8 + n];
                    System.arraycopy(b, 8, a, 0, 8); // flow, address, port: the same way back
                    System.arraycopy(b, 16, a, 8, n);
                    a[8 + 2] = (byte) ((a[8 + 2] & 1) | 0x80);
                    a[8 + 3] = (byte) 0x83;
                    u.send(new DatagramPacket(a, a.length, p.getSocketAddress()));
                } catch (IOException e) {
                    // the next one
                }
            }
        });
    }

    private static void relay(final byte[] key) throws IOException {
        final ServerSocketChannel s = ServerSocketChannel.open();
        s.socket().setReceiveBufferSize(64 * 1024);
        s.bind(new InetSocketAddress(PARTNER, RELAY), 64);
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
                        ByteBuffer h = ByteBuffer.wrap(Breaks.read(c, 27, 10_000));
                        byte[] k = Arrays.copyOfRange(h.array(), 4, 20);
                        int cmd = h.get(20);
                        int port = h.getShort(25) & 0xFFFF;
                        if (!Arrays.equals(k, key)) {
                            c.write(ByteBuffer.wrap(new byte[] {3}));
                            c.close();
                        } else if (cmd == 2) {
                            c.write(ByteBuffer.wrap(new byte[] {0}));
                            c.close();
                        } else if (port == NEVER_ANSWERED) {
                            // a real phone gives a server that stays silent 15 seconds and then says so (FastRelayCore.CONNECT_MS); without that answer
                            // the tablet rightly takes the phone itself for lost and switches its fast way off
                            LEFT.add(c);
                            Thread.sleep(15_000);
                            c.write(ByteBuffer.wrap(new byte[] {2}));
                            c.close();
                        } else if (ASKED.containsKey(port)) {
                            c.socket().setSendBufferSize(64 * 1024);
                            c.write(ByteBuffer.wrap(new byte[] {0}));
                            ASKED.remove(port).add(c);
                        } else {
                            c.write(ByteBuffer.wrap(new byte[] {1})); // everything else on the device that wants the internet: refused
                            c.close();
                        }
                    } catch (IOException | InterruptedException e) {
                        // that one is gone
                    }
                });
            }
        });
    }

    private static final BlockingQueue<SocketChannel> LEFT = new ArrayBlockingQueue<>(64);

    private static void daemon(Runnable r) {
        Thread t = new Thread(r);
        t.setDaemon(true);
        t.start();
    }
}
