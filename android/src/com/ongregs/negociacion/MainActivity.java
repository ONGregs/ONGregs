package com.ongregs.negociacion;

import android.app.Activity;
import android.media.AudioManager;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.widget.FrameLayout;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

/** Muestra index.html, incluido en la app: funciona sin conexión. */
public class MainActivity extends Activity {
    private WebView web;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        // Los botones de volumen regulan la campana.
        setVolumeControlStream(AudioManager.STREAM_MUSIC);
        int sea = getResources().getColor(R.color.sea); // getColor() a secas no existe en Android 5
        web = new WebView(this);
        web.setBackgroundColor(sea);
        web.setOverScrollMode(WebView.OVER_SCROLL_NEVER);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setTextZoom(100);
        web.addJavascriptInterface(new Bridge(), "AndroidApp");
        // Desde Android 15 la app se dibuja también bajo las barras del sistema, la cámara y el teclado:
        // el contenido deja ese margen y el fondo lo cubre.
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(sea);
        root.addView(web);
        root.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
            @Override
            public WindowInsets onApplyWindowInsets(View view, WindowInsets insets) {
                view.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                        insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
                return insets.consumeSystemWindowInsets();
            }
        });
        setContentView(root);
        listenToBack();
        web.loadUrl("file:///android_asset/index.html");
    }

    /** «Atrás» deja la app en segundo plano en vez de perder la cuenta. */
    @Override
    public void onBackPressed() {
        moveTaskToBack(true);
    }

    /**
     * Desde Android 16 no se llama a onBackPressed(): hay que registrar un OnBackInvokedCallback.
     * Se hace por reflexión porque la app se compila con el SDK de Android 6, que no lo tiene.
     */
    private void listenToBack() {
        if (Build.VERSION.SDK_INT < 36) return;
        try {
            Class<?> callback = Class.forName("android.window.OnBackInvokedCallback");
            Object toBack = Proxy.newProxyInstance(callback.getClassLoader(), new Class<?>[] {callback}, new InvocationHandler() {
                @Override
                public Object invoke(Object proxy, Method method, Object[] args) {
                    switch (method.getName()) {
                        case "onBackInvoked": moveTaskToBack(true); return null;
                        case "hashCode": return System.identityHashCode(proxy);
                        case "equals": return proxy == args[0];
                        default: return "Atrás";
                    }
                }
            });
            Object dispatcher = Activity.class.getMethod("getOnBackInvokedDispatcher").invoke(this);
            Class.forName("android.window.OnBackInvokedDispatcher")
                    .getMethod("registerOnBackInvokedCallback", int.class, callback).invoke(dispatcher, 0, toBack);
        } catch (ReflectiveOperationException e) {
            // Sin esto, «Atrás» hace lo normal del sistema.
        }
    }

    @Override
    protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }

    private class Bridge {
        @JavascriptInterface
        public void keepScreenOn(final boolean on) {
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    if (on) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                    else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                }
            });
        }
    }
}
