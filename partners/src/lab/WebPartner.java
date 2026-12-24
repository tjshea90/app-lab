package lab;

import java.io.IOException;
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;

/**
 * A small web site inside the simulated device, for a browser: the browser needs no internet and never talks to a real site.
 *   /       a page with text, 60 pictures drawn by the server, a style sheet and a script that builds a list; it reports back when it has loaded
 *   /still  the same page without anything that moves, for the watch
 */
public final class WebPartner {
    private WebPartner() {}

    public static void main(String[] args) throws Exception {
        final ServerSocketChannel s = ServerSocketChannel.open();
        s.bind(new InetSocketAddress(args[0], 8080), 64);
        System.out.println("READY");
        while (true) {
            final SocketChannel c = s.accept();
            Thread t = new Thread(() -> serve(c));
            t.setDaemon(true);
            t.start();
        }
    }

    private static void serve(SocketChannel c) {
        try (SocketChannel ch = c) {
            ch.socket().setSoTimeout(30_000);
            InputStream in = ch.socket().getInputStream();
            while (true) {
                StringBuilder head = new StringBuilder();
                while (head.indexOf("\r\n\r\n") < 0) {
                    int r = in.read();
                    if (r < 0 || head.length() > 16_000) {
                        return;
                    }
                    head.append((char) r);
                }
                String[] f = head.toString().split(" ", 3);
                String path = f.length > 1 ? f[1] : "/";
                String type = "text/html; charset=utf-8";
                String body;
                if (path.startsWith("/loaded")) {
                    System.out.println("LOADED " + path.replaceAll("[^A-Za-z0-9/?=&.-]", ""));
                    type = "text/plain";
                    body = "ok";
                } else if (path.startsWith("/pic")) {
                    type = "image/svg+xml";
                    int n = path.hashCode() & 0xFFFFFF;
                    body = "<svg xmlns='http://www.w3.org/2000/svg' width='160' height='90'><rect width='160' height='90' fill='#" + String.format("%06x", n)
                            + "'/><circle cx='80' cy='45' r='30' fill='#fff'/></svg>";
                } else if (path.startsWith("/style.css")) {
                    type = "text/css";
                    body = "body{font:16px sans-serif;margin:16px}img{width:31%;height:auto;margin:1%}li:nth-child(odd){background:#eee}";
                } else if (path.equals("/") || path.startsWith("/still")) {
                    body = page(path.startsWith("/still"));
                } else {
                    type = "text/plain";
                    body = "";
                }
                byte[] b = body.getBytes(StandardCharsets.UTF_8);
                ByteBuffer out = ByteBuffer.allocate(300 + b.length);
                out.put(("HTTP/1.1 200 OK\r\nContent-Type: " + type + "\r\nContent-Length: " + b.length + "\r\nCache-Control: no-store\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
                out.put(b);
                out.flip();
                while (out.hasRemaining()) {
                    ch.write(out);
                }
            }
        } catch (IOException e) {
            // that one is gone
        }
    }

    private static String page(boolean still) {
        StringBuilder s = new StringBuilder("<!doctype html><html><head><meta name=viewport content='width=device-width'><title>The lab's page</title>"
                + "<link rel=stylesheet href=/style.css></head><body><h1>The lab's page</h1><p>Made-up text for a test of a browser.</p>");
        for (int i = 0; i < 60; i++) {
            s.append("<img src=/pic").append(i).append(" alt=''>");
        }
        s.append("<ul id=u></ul><script>addEventListener('load',function(){var u=document.getElementById('u');for(var i=0;i<2000;i++){var l=document.createElement('li');"
                + "l.textContent='Line '+i;u.appendChild(l)}setTimeout(function(){fetch('/loaded").append(still ? "/still" : "")
                .append("?ms='+Math.round(performance.now()))},300)});</script></body></html>");
        return s.toString();
    }
}
