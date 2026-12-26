package com.ongregs.ciegas;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** Mantiene viva la partida y avisa en cada subida, también con la pantalla apagada. */
public class ClockService extends Service {
    private static final String CHANNEL = "partida";
    private static final int ID = 1;
    private static ClockService live;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable ring = this::ring;
    private PowerManager.WakeLock wake;
    private JSONArray alarms = new JSONArray();
    private int next;
    private boolean mute;

    /** Se llama siempre desde el hilo principal. */
    static void update(Context context, String json, boolean running) {
        if (live != null) {
            live.apply(json);
        } else if (running) {
            context.startForegroundService(new Intent(context, ClockService.class).putExtra("json", json));
        }
    }

    @Override
    public void onCreate() {
        super.onCreate();
        NotificationChannel channel =
                new NotificationChannel(CHANNEL, "Partida en curso", NotificationManager.IMPORTANCE_LOW);
        getSystemService(NotificationManager.class).createNotificationChannel(channel);
        wake = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "ciegas:reloj");
        wake.setReferenceCounted(false);
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        Notification starting = notification("", 0);
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(ID, starting, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
        } else {
            startForeground(ID, starting);
        }
        live = this;
        apply(intent == null ? "" : intent.getStringExtra("json"));
        return START_NOT_STICKY;
    }

    private void apply(String json) {
        // Si la interfaz se adelanta unos milisegundos al aviso, no se pierde.
        if (at(next) - System.currentTimeMillis() < 50) ring();
        handler.removeCallbacks(ring);
        String now = "";
        alarms = new JSONArray();
        next = 0;
        try {
            JSONObject data = new JSONObject(json);
            alarms = data.getJSONArray("alarms");
            mute = data.getBoolean("mute");
            now = data.getString("now");
        } catch (JSONException ignored) {
            // Sin datos válidos no hay avisos y el servicio se detiene.
        }
        plan(now);
    }

    private long at(int i) {
        JSONObject alarm = alarms.optJSONObject(i);
        return alarm == null ? Long.MAX_VALUE : alarm.optLong("at");
    }

    private void plan(String now) {
        if (next >= alarms.length()) {
            live = null;
            stopForeground(STOP_FOREGROUND_REMOVE);
            stopSelf();
            return;
        }
        long delay = Math.max(0, at(next) - System.currentTimeMillis());
        wake.acquire(delay + 60_000);
        getSystemService(NotificationManager.class).notify(ID, notification(now, at(next)));
        handler.postDelayed(ring, delay);
    }

    private void ring() {
        handler.removeCallbacks(ring);
        JSONObject alarm = alarms.optJSONObject(next);
        if (alarm == null) return;
        next++;
        Chime.play(getApplicationContext(), mute);
        plan(alarm.optString("text"));
    }

    private Notification notification(String blinds, long until) {
        PendingIntent open = PendingIntent.getActivity(this, 0,
                new Intent(this, MainActivity.class), PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder builder = new Notification.Builder(this, CHANNEL)
                .setSmallIcon(R.drawable.ic_stat)
                .setColor(getColor(R.color.felt))
                .setContentTitle(blinds.isEmpty() ? "Partida en curso" : "Ciegas " + blinds)
                .setContentIntent(open)
                .setOngoing(true)
                .setOnlyAlertOnce(true);
        if (Build.VERSION.SDK_INT >= 31) {
            builder.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE);
        }
        if (until > 0) {
            builder.setContentText("Tiempo hasta la próxima subida")
                    .setShowWhen(true).setWhen(until)
                    .setUsesChronometer(true).setChronometerCountDown(true);
        }
        return builder.build();
    }

    @Override
    public void onDestroy() {
        handler.removeCallbacks(ring);
        if (live == this) live = null;
        if (wake.isHeld()) wake.release();
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
