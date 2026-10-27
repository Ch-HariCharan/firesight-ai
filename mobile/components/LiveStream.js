import React, { useState } from 'react';
import { View, Text, StyleSheet, TouchableOpacity, ActivityIndicator } from 'react-native';
import { WebView } from 'react-native-webview';

export default function LiveStream({ streamUrl, isConnected, onRefresh }) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  // HTML content rendering the live MJPEG stream with responsive dark CCTV container
  const htmlContent = `
    <!DOCTYPE html>
    <html>
      <head>
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
        <style>
          * { margin: 0; padding: 0; box-sizing: border-box; background: #000; }
          body, html { width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; overflow: hidden; }
          img { width: 100%; height: 100%; object-fit: contain; }
        </style>
      </head>
      <body>
        <img 
          src="${streamUrl}" 
          onerror="window.ReactNativeWebView.postMessage('ERROR')" 
          onload="window.ReactNativeWebView.postMessage('LOADED')" 
        />
      </body>
    </html>
  `;

  return (
    <View style={styles.container}>
      {/* CCTV Header Overlay */}
      <View style={styles.cctvHeader}>
        <View style={styles.liveBadge}>
          <View style={[styles.pulseDot, { backgroundColor: isConnected ? '#10b981' : '#ef4444' }]} />
          <Text style={styles.liveText}>{isConnected ? 'LIVE CCTV' : 'OFFLINE'}</Text>
        </View>
        <Text style={styles.streamTarget} numberOfLines={1}>{streamUrl}</Text>
      </View>

      {/* Stream Viewer */}
      <View style={styles.streamBox}>
        <WebView
          key={streamUrl}
          source={{ html: htmlContent }}
          style={styles.webview}
          scrollEnabled={false}
          onLoadEnd={() => setLoading(false)}
          onError={() => {
            setError(true);
            setLoading(false);
          }}
          onMessage={(event) => {
            if (event.nativeEvent.data === 'ERROR') setError(true);
            if (event.nativeEvent.data === 'LOADED') {
              setError(false);
              setLoading(false);
            }
          }}
        />

        {loading && (
          <View style={styles.centerOverlay}>
            <ActivityIndicator size="large" color="#f97316" />
            <Text style={styles.overlayText}>Connecting to Camera Node...</Text>
          </View>
        )}

        {error && (
          <View style={styles.centerOverlay}>
            <Text style={styles.errorTitle}>Stream Disconnected</Text>
            <Text style={styles.errorSubtitle}>Ensure Vision Node & Backend are running</Text>
            <TouchableOpacity style={styles.retryBtn} onPress={onRefresh}>
              <Text style={styles.retryBtnText}>Retry Connection</Text>
            </TouchableOpacity>
          </View>
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    backgroundColor: '#111827',
    borderRadius: 14,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.08)',
    marginBottom: 16,
  },
  cctvHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 12,
    paddingVertical: 8,
    backgroundColor: 'rgba(0, 0, 0, 0.4)',
  },
  liveBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  pulseDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
  },
  liveText: {
    color: '#fff',
    fontSize: 11,
    fontWeight: '700',
    letterSpacing: 1,
  },
  streamTarget: {
    color: '#9ca3af',
    fontSize: 11,
    maxWidth: '65%',
  },
  streamBox: {
    width: '100%',
    height: 220,
    backgroundColor: '#000',
    position: 'relative',
  },
  webview: {
    width: '100%',
    height: '100%',
    backgroundColor: '#000',
  },
  centerOverlay: {
    ...StyleSheet.absoluteFillObject,
    backgroundColor: 'rgba(10, 15, 25, 0.92)',
    justifyContent: 'center',
    alignItems: 'center',
    padding: 20,
  },
  overlayText: {
    color: '#e5e7eb',
    fontSize: 13,
    marginTop: 10,
    fontWeight: '600',
  },
  errorTitle: {
    color: '#ef4444',
    fontSize: 15,
    fontWeight: '700',
    marginBottom: 4,
  },
  errorSubtitle: {
    color: '#9ca3af',
    fontSize: 12,
    textAlign: 'center',
    marginBottom: 14,
  },
  retryBtn: {
    backgroundColor: 'rgba(239, 68, 68, 0.2)',
    borderWidth: 1,
    borderColor: '#ef4444',
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 8,
  },
  retryBtnText: {
    color: '#fff',
    fontSize: 12,
    fontWeight: '700',
  },
});
