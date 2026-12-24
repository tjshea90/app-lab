package lab;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;
import java.util.ArrayList;
import java.util.List;

/**
 * The table of ways a connection breaks (RULES.md, "Connection faults"), for any app that carries other apps' connections. A partner says how a pair
 * of ends is made; this class does the rest. The side that did not break the connection keeps its end open and does nothing until the program ends.
 */
final class Breaks {
    enum Who { NEAR, FAR }

    enum How { CLOSE, RESET, CLOSE_THEN_RESET, SILENCE }

    enum When { CONNECTING, QUIET, OWN_DATA_UNREAD, OTHERS_DATA_UNREAD }

    /** The two ends of one connection through the app: near = the device that asked, far = the server. */
    static final class Pair {
        SocketChannel near;
        SocketChannel far;
    }

    interface Maker {
        /** A connection through the app, open at both ends. */
        Pair open() throws Exception;

        /** A connection through the app whose far end has not answered yet and never will (far is null). */
        Pair connecting() throws Exception;

        /** The far end refuses a new connection. */
        void refused() throws Exception;

        /** Is the near end itself already connected while the far end has not answered (it speaks to the app, not through a VPN)? Only then can it close politely. */
        boolean nearIsConnected();
    }

    /** Everything held open: a reference keeps an end from being closed by the garbage collector. */
    private static final List<Pair> HELD = new ArrayList<>();
    private static int made;
    private static int failed;

    private Breaks() {}

    /** Ordinary use of the app by its partner: an exception says what did not work. */
    interface Use {
        void run() throws Exception;
    }

    /** Waits for the runner's word. The file "use": one round of ordinary use (asked for the old version and for the new one). The file "go": the breaking begins. */
    static void orders(Use use) throws InterruptedException {
        java.io.File dir = new java.io.File("/data/local/tmp/lab");
        java.io.File ask = new java.io.File(dir, "use");
        java.io.File go = new java.io.File(dir, "go");
        System.out.println("READY");
        while (!go.exists()) {
            if (ask.exists() && ask.delete()) {
                try {
                    use.run();
                    System.out.println("USED ok");
                } catch (Exception e) {
                    System.out.println("USED failed: " + e);
                }
            }
            Thread.sleep(200);
        }
    }

    static void all(Maker m) {
        for (When when : When.values()) {
            for (Who who : Who.values()) {
                for (How how : How.values()) {
                    if (when == When.CONNECTING && who == Who.FAR) {
                        continue; // a far end that has not answered can only refuse (below) or stay silent (the near side's SILENCE)
                    }
                    if (when == When.CONNECTING && how == How.CLOSE_THEN_RESET && !m.nearIsConnected()) {
                        continue; // nothing to close politely yet
                    }
                    String name = when + " " + who + " " + how;
                    try {
                        one(m, when, who, how);
                        made++;
                        System.out.println("CASE ok " + name);
                    } catch (Exception e) {
                        failed++;
                        System.out.println("CASE failed " + name + ": " + e);
                    }
                }
            }
        }
        try {
            m.refused();
            made++;
            System.out.println("CASE ok CONNECTING FAR REFUSED");
        } catch (Exception e) {
            failed++;
            System.out.println("CASE failed CONNECTING FAR REFUSED: " + e);
        }
        System.out.println("BREAKS made=" + made + " failed=" + failed + " held=" + HELD.size());
    }

    private static void one(Maker m, When when, Who who, How how) throws Exception {
        Pair p = when == When.CONNECTING ? m.connecting() : m.open();
        HELD.add(p);
        SocketChannel breaker = who == Who.NEAR ? p.near : p.far;
        SocketChannel other = who == Who.NEAR ? p.far : p.near;
        switch (when) {
            case CONNECTING:
                Thread.sleep(300);
                break;
            case QUIET:
                say(p.near, p.far, 1000);
                say(p.far, p.near, 1000);
                break;
            case OWN_DATA_UNREAD:
                fill(breaker);
                break;
            case OTHERS_DATA_UNREAD:
                fill(other);
                break;
            default:
                throw new IllegalStateException();
        }
        switch (how) {
            case CLOSE:
                breaker.close();
                break;
            case RESET:
                reset(breaker);
                break;
            case CLOSE_THEN_RESET:
                breaker.socket().shutdownOutput();
                Thread.sleep(2000);
                reset(breaker);
                break;
            default:
                break; // silence
        }
    }

    static void reset(SocketChannel c) throws IOException {
        c.socket().setSoLinger(true, 0);
        c.close();
    }

    /** n bytes from one end to the other; they must arrive. */
    static void say(SocketChannel from, SocketChannel to, int n) throws IOException {
        from.write(ByteBuffer.wrap(new byte[n]));
        read(to, n, 10_000);
    }

    static byte[] read(SocketChannel c, int n, int ms) throws IOException {
        c.socket().setSoTimeout(ms);
        byte[] b = new byte[n];
        int off = 0;
        java.io.InputStream in = c.socket().getInputStream();
        while (off < n) {
            int r = in.read(b, off, n - off);
            if (r < 0) {
                throw new IOException("closed after " + off + " of " + n + " bytes");
            }
            off += r;
        }
        return b;
    }

    /** Writes until nothing more is taken for a second: every buffer on the way is full. */
    static long fill(SocketChannel c) throws Exception {
        c.configureBlocking(false);
        ByteBuffer b = ByteBuffer.allocate(64 * 1024);
        long sent = 0;
        long last = System.nanoTime();
        while (System.nanoTime() - last < 1_000_000_000L && sent < 64L * 1024 * 1024) {
            b.clear();
            int w = c.write(b);
            if (w > 0) {
                sent += w;
                last = System.nanoTime();
            } else {
                Thread.sleep(20);
            }
        }
        c.configureBlocking(true);
        if (sent >= 64L * 1024 * 1024) {
            throw new IOException("the other end reads although it should not");
        }
        return sent;
    }

    static SocketChannel connect(String host, int port, int ms) throws IOException {
        SocketChannel c = SocketChannel.open();
        try {
            c.socket().setReceiveBufferSize(64 * 1024);
            c.socket().setSendBufferSize(64 * 1024);
            c.socket().connect(new InetSocketAddress(host, port), ms);
            return c;
        } catch (IOException | RuntimeException e) {
            c.close();
            throw e;
        }
    }
}
