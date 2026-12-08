package com.firesight.mobile;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.ImageFormat;
import android.graphics.Rect;
import android.graphics.SurfaceTexture;
import android.graphics.YuvImage;
import android.hardware.Camera;
import android.os.Build;
import android.os.Bundle;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.TextureView;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.io.ByteArrayOutputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;

@SuppressWarnings("deprecation")
public class MainActivity extends Activity {

    private static final String PREFS_NAME = "FireSightPrefs";
    private static final String KEY_SERVER_URL = "server_url";
    private static final String DEFAULT_WIFI_URL = "http://192.168.29.80:5000/mobile";
    private static final String EMULATOR_URL = "http://10.0.2.2:5000/mobile";
    private static final String USB_URL = "http://localhost:5000/mobile";
    private static final int REQ_CAMERA_PERMISSION = 1001;

    private WebView webView;
    private LinearLayout serverPanel;
    private EditText urlInput;
    private TextureView hiddenTextureView;

    private String currentUrl = DEFAULT_WIFI_URL;
    private SharedPreferences prefs;

    // Native Camera Streaming State
    private Camera nativeCamera = null;
    private volatile boolean isCameraStreaming = false;
    private boolean pendingFrontCamera = false;
    private long lastFrameSentMs = 0L;
    private long lastVibrateMs = 0L;
    private final AtomicBoolean uploadInFlight = new AtomicBoolean(false);
    private final ExecutorService uploadExecutor = Executors.newSingleThreadExecutor();

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE);
        currentUrl = prefs.getString(KEY_SERVER_URL, DEFAULT_WIFI_URL);

        // Root dark layout
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.parseColor("#0B0F19"));
        root.setLayoutParams(new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
        ));

        // 1. Compact Native Top Bar (Server Switcher Toggle)
        LinearLayout topBar = new LinearLayout(this);
        topBar.setOrientation(LinearLayout.HORIZONTAL);
        topBar.setGravity(Gravity.CENTER_VERTICAL);
        topBar.setBackgroundColor(Color.parseColor("#0F172A"));
        topBar.setPadding(dp(12), dp(8), dp(12), dp(8));

        TextView brandLabel = new TextView(this);
        brandLabel.setText("FIRESIGHT-AI APK");
        brandLabel.setTextColor(Color.parseColor("#F97316"));
        brandLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        brandLabel.setTypeface(null, android.graphics.Typeface.BOLD);
        LinearLayout.LayoutParams brandLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        brandLabel.setLayoutParams(brandLp);

        Button btnServerToggle = new Button(this);
        btnServerToggle.setText("Server IP");
        btnServerToggle.setTextColor(Color.WHITE);
        btnServerToggle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        btnServerToggle.setBackgroundColor(Color.parseColor("#1E293B"));
        btnServerToggle.setPadding(dp(10), dp(4), dp(10), dp(4));

        Button btnReload = new Button(this);
        btnReload.setText("Reload");
        btnReload.setTextColor(Color.WHITE);
        btnReload.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        btnReload.setBackgroundColor(Color.parseColor("#1E293B"));
        btnReload.setPadding(dp(10), dp(4), dp(10), dp(4));
        LinearLayout.LayoutParams reloadLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        reloadLp.leftMargin = dp(6);
        btnReload.setLayoutParams(reloadLp);

        topBar.addView(brandLabel);
        topBar.addView(btnServerToggle);
        topBar.addView(btnReload);

        // 2. Collapsible Server URL Panel
        serverPanel = new LinearLayout(this);
        serverPanel.setOrientation(LinearLayout.VERTICAL);
        serverPanel.setBackgroundColor(Color.parseColor("#111827"));
        serverPanel.setPadding(dp(12), dp(10), dp(12), dp(10));
        serverPanel.setVisibility(View.GONE);

        LinearLayout inputRow = new LinearLayout(this);
        inputRow.setOrientation(LinearLayout.HORIZONTAL);

        urlInput = new EditText(this);
        urlInput.setText(currentUrl);
        urlInput.setHint("http://192.168.x.x:5000/mobile");
        urlInput.setTextColor(Color.WHITE);
        urlInput.setHintTextColor(Color.parseColor("#6B7280"));
        urlInput.setBackgroundColor(Color.parseColor("#1F2937"));
        urlInput.setPadding(dp(10), dp(8), dp(10), dp(8));
        urlInput.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        urlInput.setSingleLine(true);
        LinearLayout.LayoutParams inputLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        urlInput.setLayoutParams(inputLp);

        Button btnConnect = new Button(this);
        btnConnect.setText("Connect");
        btnConnect.setTextColor(Color.WHITE);
        btnConnect.setBackgroundColor(Color.parseColor("#F97316"));
        btnConnect.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        LinearLayout.LayoutParams connLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        connLp.leftMargin = dp(8);
        btnConnect.setLayoutParams(connLp);

        inputRow.addView(urlInput);
        inputRow.addView(btnConnect);

        // Quick Preset Chips (Wi-Fi / Emulator / USB)
        LinearLayout presetsRow = new LinearLayout(this);
        presetsRow.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams presetsLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        presetsLp.topMargin = dp(8);
        presetsRow.setLayoutParams(presetsLp);

        presetsRow.addView(makePresetButton("Wi-Fi LAN", DEFAULT_WIFI_URL));
        presetsRow.addView(makePresetButton("Emulator", EMULATOR_URL));
        presetsRow.addView(makePresetButton("USB Wire", USB_URL));

        serverPanel.addView(inputRow);
        serverPanel.addView(presetsRow);

        // 3. Hidden 1x1 TextureView for guaranteed Camera preview surface across OEMs
        hiddenTextureView = new TextureView(this);
        hiddenTextureView.setAlpha(0.01f);
        hiddenTextureView.setLayoutParams(new LinearLayout.LayoutParams(1, 1));

        // 4. WebView hosting FireSight Mobile UI
        webView = new WebView(this);
        webView.setBackgroundColor(Color.parseColor("#0B0F19"));
        webView.setLayoutParams(new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        WebSettings ws = webView.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        ws.setMediaPlaybackRequiresUserGesture(false);
        ws.setLoadWithOverviewMode(true);
        ws.setUseWideViewPort(true);
        ws.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);

        webView.addJavascriptInterface(new AndroidCameraBridge(), "AndroidNativeCamera");

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onPermissionRequest(final PermissionRequest request) {
                runOnUiThread(() -> request.grant(request.getResources()));
            }
        });

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request.isForMainFrame()) {
                    showOfflineHelp();
                }
            }
        });

        root.addView(topBar);
        root.addView(serverPanel);
        root.addView(hiddenTextureView);
        root.addView(webView);
        setContentView(root);

        // Button Actions
        btnServerToggle.setOnClickListener(v -> {
            serverPanel.setVisibility(serverPanel.getVisibility() == View.VISIBLE ? View.GONE : View.VISIBLE);
        });
        btnReload.setOnClickListener(v -> connectToServer(currentUrl));
        btnConnect.setOnClickListener(v -> {
            String entered = urlInput.getText().toString().trim();
            if (!entered.isEmpty()) {
                connectToServer(entered);
                serverPanel.setVisibility(View.GONE);
            }
        });

        // Request Camera Permission proactively on launch
        ensureCameraPermission();

        // Load saved FireSight server
        connectToServer(currentUrl);
    }

    private Button makePresetButton(String title, final String targetUrl) {
        Button b = new Button(this);
        b.setText(title);
        b.setTextColor(Color.parseColor("#FDBA74"));
        b.setBackgroundColor(Color.parseColor("#1E293B"));
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        lp.rightMargin = dp(6);
        b.setLayoutParams(lp);
        b.setOnClickListener(v -> {
            urlInput.setText(targetUrl);
            connectToServer(targetUrl);
            serverPanel.setVisibility(View.GONE);
        });
        return b;
    }

    private void connectToServer(String rawUrl) {
        String formatted = rawUrl.trim();
        if (!formatted.startsWith("http://") && !formatted.startsWith("https://")) {
            formatted = "http://" + formatted;
        }
        if (!formatted.endsWith("/mobile") && !formatted.contains("/mobile?")) {
            if (formatted.endsWith("/")) {
                formatted = formatted + "mobile";
            } else if (!formatted.substring(8).contains("/")) {
                formatted = formatted + "/mobile";
            }
        }
        currentUrl = formatted;
        prefs.edit().putString(KEY_SERVER_URL, currentUrl).apply();
        urlInput.setText(currentUrl);
        webView.loadUrl(currentUrl);
    }

    private String getBaseServerUrl() {
        int idx = currentUrl.indexOf("/mobile");
        if (idx > 0) {
            return currentUrl.substring(0, idx);
        }
        return currentUrl.replaceAll("/+$", "");
    }

    private void showOfflineHelp() {
        serverPanel.setVisibility(View.VISIBLE);
        String html = "<html><body style='background:#0b0f19;color:#f9fafb;font-family:sans-serif;padding:24px;'>"
                + "<h2 style='color:#f97316;'>FireSight-AI Server Not Reached</h2>"
                + "<p style='color:#9ca3af;'>Attempted: <code>" + currentUrl + "</code></p>"
                + "<ol style='color:#d1d5db;line-height:1.7;'>"
                + "<li>Run <b>python app.py</b> on your laptop.</li>"
                + "<li>Connect laptop &amp; phone to the same Wi-Fi (or Mobile Hotspot).</li>"
                + "<li>Make sure Windows Firewall allows Python (port 5000).</li>"
                + "<li>Tap <b>Server IP</b> above to enter your laptop's IP, then tap <b>Connect</b>.</li>"
                + "</ol>"
                + "</body></html>";
        webView.loadDataWithBaseURL(null, html, "text/html", "UTF-8", null);
    }

    private boolean ensureCameraPermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(new String[]{Manifest.permission.CAMERA}, REQ_CAMERA_PERMISSION);
                return false;
            }
        }
        return true;
    }

    private int findCameraId(boolean useFront) {
        int targetFacing = useFront ? Camera.CameraInfo.CAMERA_FACING_FRONT : Camera.CameraInfo.CAMERA_FACING_BACK;
        int count = Camera.getNumberOfCameras();
        for (int i = 0; i < count; i++) {
            Camera.CameraInfo info = new Camera.CameraInfo();
            Camera.getCameraInfo(i, info);
            if (info.facing == targetFacing) {
                return i;
            }
        }
        return count > 0 ? 0 : -1;
    }

    private synchronized boolean startNativeCameraInternal(boolean useFront) {
        stopNativeCameraInternal();
        if (!ensureCameraPermission()) {
            return false;
        }
        int camId = findCameraId(useFront);
        if (camId < 0) {
            return false;
        }

        try {
            Camera.CameraInfo info = new Camera.CameraInfo();
            Camera.getCameraInfo(camId, info);
            final int sensorRot = info.orientation;

            nativeCamera = Camera.open(camId);
            Camera.Parameters params = nativeCamera.getParameters();
            params.setPreviewFormat(ImageFormat.NV21);

            // Pick a fast 640x480 or closest smaller resolution
            List<Camera.Size> sizes = params.getSupportedPreviewSizes();
            Camera.Size chosen = sizes.get(0);
            for (Camera.Size s : sizes) {
                if (s.width <= 640 && s.height <= 480) {
                    if (s.width >= chosen.width || chosen.width > 640) {
                        chosen = s;
                    }
                }
            }
            params.setPreviewSize(chosen.width, chosen.height);
            nativeCamera.setParameters(params);

            SurfaceTexture st = hiddenTextureView.getSurfaceTexture();
            if (st != null) {
                nativeCamera.setPreviewTexture(st);
            } else {
                nativeCamera.setPreviewTexture(new SurfaceTexture(10));
            }

            final int pw = chosen.width;
            final int ph = chosen.height;
            isCameraStreaming = true;

            nativeCamera.setPreviewCallback((data, camera) -> {
                if (!isCameraStreaming || data == null) return;
                long now = System.currentTimeMillis();
                if (now - lastFrameSentMs < 95) return; // ~10 FPS
                if (!uploadInFlight.compareAndSet(false, true)) return;
                lastFrameSentMs = now;

                final byte[] nv21Copy = data.clone();
                uploadExecutor.execute(() -> {
                    try {
                        YuvImage yuv = new YuvImage(nv21Copy, ImageFormat.NV21, pw, ph, null);
                        ByteArrayOutputStream baos = new ByteArrayOutputStream();
                        yuv.compressToJpeg(new Rect(0, 0, pw, ph), 72, baos);
                        byte[] jpegBytes = baos.toByteArray();

                        URL url = new URL(getBaseServerUrl() + "/api/phone_frame?rot=" + sensorRot);
                        HttpURLConnection conn = (HttpURLConnection) url.openConnection();
                        conn.setRequestMethod("POST");
                        conn.setConnectTimeout(1500);
                        conn.setReadTimeout(1500);
                        conn.setDoOutput(true);
                        conn.setRequestProperty("Content-Type", "image/jpeg");
                        try (OutputStream os = conn.getOutputStream()) {
                            os.write(jpegBytes);
                        }
                        conn.getResponseCode();
                        conn.disconnect();
                    } catch (Exception ignored) {
                    } finally {
                        uploadInFlight.set(false);
                    }
                });
            });

            nativeCamera.startPreview();
            return true;
        } catch (Exception e) {
            stopNativeCameraInternal();
            return false;
        }
    }

    private synchronized void stopNativeCameraInternal() {
        isCameraStreaming = false;
        if (nativeCamera != null) {
            try {
                nativeCamera.setPreviewCallback(null);
                nativeCamera.stopPreview();
                nativeCamera.release();
            } catch (Exception ignored) {
            }
            nativeCamera = null;
        }
    }

    private class AndroidCameraBridge {
        @JavascriptInterface
        public boolean startCamera(boolean useFront) {
            pendingFrontCamera = useFront;
            return startNativeCameraInternal(useFront);
        }

        @JavascriptInterface
        public void stopCamera() {
            stopNativeCameraInternal();
        }

        @JavascriptInterface
        public void vibrateAlert() {
            long now = System.currentTimeMillis();
            if (now - lastVibrateMs < 2000) return;
            lastVibrateMs = now;
            Vibrator v = (Vibrator) getSystemService(Context.VIBRATOR_SERVICE);
            if (v != null && v.hasVibrator()) {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    v.vibrate(VibrationEffect.createOneShot(450, VibrationEffect.DEFAULT_AMPLITUDE));
                } else {
                    v.vibrate(450);
                }
            }
        }
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_CAMERA_PERMISSION && grantResults.length > 0
                && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
            Toast.makeText(this, "Camera permission granted!", Toast.LENGTH_SHORT).show();
        }
    }

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onPause() {
        super.onPause();
        stopNativeCameraInternal();
    }

    @Override
    protected void onDestroy() {
        stopNativeCameraInternal();
        uploadExecutor.shutdownNow();
        super.onDestroy();
    }

    private int dp(int value) {
        return (int) TypedValue.applyDimension(
                TypedValue.COMPLEX_UNIT_DIP, value, getResources().getDisplayMetrics());
    }
}
