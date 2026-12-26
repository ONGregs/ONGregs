package com.ongregs.ciegas;

import android.content.Context;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.media.MediaPlayer;
import android.os.VibrationEffect;
import android.os.Vibrator;

/** Sonido de subida de nivel. Usa el volumen multimedia y baja un momento la música que esté sonando. */
final class Chime {
    private Chime() {}

    static void play(Context context, boolean mute) {
        Vibrator vibrator = context.getSystemService(Vibrator.class);
        if (vibrator != null) {
            vibrator.vibrate(VibrationEffect.createWaveform(new long[]{0, 250, 120, 250}, -1));
        }
        if (mute) return;
        AudioAttributes attributes = new AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                .build();
        AudioManager audio = context.getSystemService(AudioManager.class);
        MediaPlayer player = MediaPlayer.create(context, R.raw.chime, attributes, audio.generateAudioSessionId());
        if (player == null) return;
        AudioFocusRequest focus = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
                .setAudioAttributes(attributes)
                .build();
        audio.requestAudioFocus(focus);
        player.setOnCompletionListener(done -> {
            done.release();
            audio.abandonAudioFocusRequest(focus);
        });
        player.start();
    }
}
