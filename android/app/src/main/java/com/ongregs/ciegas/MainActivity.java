package com.ongregs.ciegas;

import android.Manifest;
import android.app.Activity;
import android.content.pm.PackageManager;
import android.media.AudioManager;
import android.os.Build;
import android.os.Bundle;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.IOException;

/** Muestra la interfaz (carpeta web/, incluida en el APK) y la conecta con el servicio de avisos. */
public class MainActivity extends Activity {
    private static final String HOST = "ciegas.local";
    private WebView web;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        setVolumeControlStream(AudioManager.STREAM_MUSIC);
        web = new WebView(this);
        web.setBackgroundColor(getColor(R.color.felt));
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setTextZoom(100);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                String path = request.getUrl().getPath();
                if (HOST.equals(request.getUrl().getHost()) && path != null) {
                    String type = path.endsWith(".html") ? "text/html"
                            : path.endsWith(".woff2") ? "font/woff2" : "application/octet-stream";
                    try {
                        return new WebResourceResponse(type, "utf-8", getAssets().open(path.substring(1)));
                    } catch (IOException ignored) {
                        // No está en el APK: respuesta vacía, nunca sale a la red.
                    }
                }
                return new WebResourceResponse("text/plain", "utf-8", null);
            }
        });
        web.addJavascriptInterface(new Bridge(), "Android");
        setContentView(web);
        web.loadUrl("https://" + HOST + "/index.html");
    }

    /** Atrás no cierra la partida: deja la app en segundo plano. */
    @Override
    public void onBackPressed() {
        moveTaskToBack(true);
    }

    @Override
    protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }

    private class Bridge {
        @JavascriptInterface
        public void bell() {
            runOnUiThread(() -> Chime.play(getApplicationContext(), false));
        }

        @JavascriptInterface
        public void schedule(String json) {
            runOnUiThread(() -> {
                boolean running;
                try {
                    running = new JSONObject(json).getJSONArray("alarms").length() > 0;
                } catch (JSONException e) {
                    return;
                }
                if (running) {
                    getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                    askNotifications();
                } else {
                    getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                }
                ClockService.update(MainActivity.this, json, running);
            });
        }
    }

    private void askNotifications() {
        if (Build.VERSION.SDK_INT >= 33 && !getPreferences(MODE_PRIVATE).getBoolean("asked", false)
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            getPreferences(MODE_PRIVATE).edit().putBoolean("asked", true).apply();
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
        }
    }
}
