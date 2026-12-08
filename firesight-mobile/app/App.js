import React, { useState, useEffect, useRef } from 'react';
import {
  StyleSheet,
  Text,
  View,
  TextInput,
  TouchableOpacity,
  ScrollView,
  SafeAreaView,
  Alert,
  Vibration,
  ActivityIndicator,
  Animated,
} from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { WebView } from 'react-native-webview';

// Default local network IP address of your host PC (port 8000)
// Change this to your laptop's current Wi-Fi IP address so the mobile phone can connect
const DEFAULT_BACKEND_IP = '192.168.29.80';
const DEFAULT_BACKEND_PORT = '8000';

export default function App() {
  // Configuration State
  const [backendIp, setBackendIp] = useState(DEFAULT_BACKEND_IP);
  const [backendPort, setBackendPort] = useState(DEFAULT_BACKEND_PORT);
  const [showNetworkConfig, setShowNetworkConfig] = useState(false);

  // Camera & Facility State
  const [cameraUrl, setCameraUrl] = useState('0');
  const [facilityAddress, setFacilityAddress] = useState('123 Main St, Apartment 4B');
  const [activeSource, setActiveSource] = useState('Webcam (Device 0)');
  const [isSwitchingCamera, setIsSwitchingCamera] = useState(false);

  // Telemetry & Alert State
  const [isConnected, setIsConnected] = useState(false);
  const [isFireDetected, setIsFireDetected] = useState(false);
  const [confidence, setConfidence] = useState(0);
  const [threatType, setThreatType] = useState('NONE');
  const [personCount, setPersonCount] = useState(0);
  const [isDispatching, setIsDispatching] = useState(false);
  const [streamKey, setStreamKey] = useState(Date.now());

  // WebSocket reference & Pulsing animation
  const wsRef = useRef(null);
  const pulseAnim = useRef(new Animated.Value(1)).current;

  const backendHttpUrl = `http://${backendIp}:${backendPort}`;
  const backendWsUrl = `ws://${backendIp}:${backendPort}/alerts`;
  const streamUrl = `${backendHttpUrl}/stream`;

  // Start / Stop flashing animation when fire is detected
  useEffect(() => {
    let animation = null;
    if (isFireDetected) {
      animation = Animated.loop(
        Animated.sequence([
          Animated.timing(pulseAnim, {
            toValue: 1.04,
            duration: 400,
            useNativeDriver: true,
          }),
          Animated.timing(pulseAnim, {
            toValue: 0.98,
            duration: 400,
            useNativeDriver: true,
          }),
        ])
      );
      animation.start();

      // Trigger continuous alarm vibration pattern on physical phone
      Vibration.vibrate([0, 500, 200, 500], true);
    } else {
      Vibration.cancel();
      pulseAnim.setValue(1);
    }

    return () => {
      if (animation) animation.stop();
      Vibration.cancel();
    };
  }, [isFireDetected]);

  // Connect to Backend WebSocket Alert Stream
  useEffect(() => {
    let reconnectTimer = null;

    const connectWebSocket = () => {
      try {
        const ws = new WebSocket(backendWsUrl);
        wsRef.current = ws;

        ws.onopen = () => {
          setIsConnected(true);
        };

        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            const fireActive = data.status === 'FIRE_DETECTED';
            setIsFireDetected(fireActive);
            setConfidence(data.confidence || 0);
            setThreatType(data.threat_type || 'NONE');
            if (data.person_count !== undefined) {
              setPersonCount(data.person_count);
            }
            if (data.source) {
              setActiveSource(data.source);
            }
          } catch (err) {
            console.error('Failed to parse alert JSON:', err);
          }
        };

        ws.onerror = () => {
          setIsConnected(false);
        };

        ws.onclose = () => {
          setIsConnected(false);
          // Auto-reconnect after 3 seconds
          reconnectTimer = setTimeout(connectWebSocket, 3000);
        };
      } catch (err) {
        setIsConnected(false);
        reconnectTimer = setTimeout(connectWebSocket, 3000);
      }
    };

    connectWebSocket();

    return () => {
      if (wsRef.current) wsRef.current.close();
      if (reconnectTimer) clearTimeout(reconnectTimer);
    };
  }, [backendIp, backendPort]);

  // 1. User Input: Connect CCTV Camera or Webcam Fallback
  const handleConnectCamera = async () => {
    const targetSource = cameraUrl.trim();
    if (!targetSource) {
      Alert.alert('Invalid Input', 'Please enter an RTSP/HTTP URL or "0" for webcam.');
      return;
    }

    setIsSwitchingCamera(true);
    try {
      const response = await fetch(`${backendHttpUrl}/set_camera`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ camera_url: targetSource }),
      });

      const data = await response.json();
      if (data.success) {
        setActiveSource(data.source_type || data.active_source);
        setStreamKey(Date.now()); // Force WebView refresh

        if (data.is_fallback) {
          Alert.alert(
            '⚠️ Seamless Webcam Fallback',
            `The IP stream "${targetSource}" could not be reached.\n\nFireSight-AI automatically engaged your laptop's built-in webcam so your presentation can proceed seamlessly!`
          );
        } else {
          Alert.alert('Camera Connected', data.message);
        }
      } else {
        Alert.alert('Connection Error', data.message);
      }
    } catch (err) {
      Alert.alert(
        'Backend Unreachable',
        `Could not reach gateway at ${backendHttpUrl}.\nCheck your Wi-Fi network and ensure backend/main.py is running.`
      );
    } finally {
      setIsSwitchingCamera(false);
    }
  };

  // 2. Emergency Action: Dispatch Fire Station SOS
  const handleDispatch = () => {
    Alert.alert(
      '🚨 CONFIRM EMERGENCY SOS',
      `Dispatch Emergency Services (Fire Station & First Responders) immediately to:\n\n${facilityAddress}?`,
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'DISPATCH NOW',
          style: 'destructive',
          onPress: async () => {
            setIsDispatching(true);
            try {
              const response = await fetch(`${backendHttpUrl}/dispatch`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                  address: facilityAddress,
                  threat_details: `Active Fire Threat (${confidence}% Confidence) - ${personCount} occupants present`,
                }),
              });

              const data = await response.json();
              if (data.success) {
                Alert.alert(
                  '🚒 Fire Station Notified!',
                  `Emergency Units Dispatched!\n\nTarget: ${data.address}\nDispatch ID: ${data.dispatch_id}\nTime: ${data.timestamp}`
                );
              } else {
                Alert.alert('Dispatch Error', 'Failed to transmit SOS payload.');
              }
            } catch (err) {
              Alert.alert('Dispatch Failed', 'Could not communicate with backend gateway.');
            } finally {
              setIsDispatching(false);
            }
          },
        },
      ]
    );
  };

  // 3. Stand Down / False Alarm Override
  const handleStandDown = () => {
    setIsFireDetected(false);
    Vibration.cancel();
    Alert.alert('Alarm Silenced', 'Local emergency alert muted. System resumed monitoring.');
  };

  // HTML content rendering the responsive multipart/x-mixed-replace MJPEG video
  const mjpegHtml = `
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
        <img src="${streamUrl}?t=${streamKey}" onerror="this.src=''" />
      </body>
    </html>
  `;

  return (
    <SafeAreaView style={[styles.safeArea, isFireDetected && styles.safeAreaAlert]}>
      <StatusBar style="light" />
      <ScrollView
        contentContainerStyle={styles.scrollContent}
        keyboardShouldPersistTaps="handled"
      >
        {/* App Top Bar */}
        <View style={styles.headerBar}>
          <View style={styles.brandContainer}>
            <Text style={styles.brandIcon}>🔥</Text>
            <View>
              <Text style={styles.brandTitle}>FIRESIGHT-AI</Text>
              <Text style={styles.brandSubtitle}>CCTV CRISIS MONITORING</Text>
            </View>
          </View>

          {/* Connection Status Pill */}
          <TouchableOpacity
            style={[
              styles.connectionBadge,
              isConnected ? styles.badgeConnected : styles.badgeOffline,
            ]}
            onPress={() => setShowNetworkConfig(!showNetworkConfig)}
            activeOpacity={0.8}
          >
            <View
              style={[
                styles.pulseIndicator,
                { backgroundColor: isConnected ? '#10b981' : '#ef4444' },
              ]}
            />
            <Text style={styles.connectionText}>
              {isConnected ? 'LIVE' : 'OFFLINE'}
            </Text>
            <Text style={styles.configGear}>⚙️</Text>
          </TouchableOpacity>
        </View>

        {/* Optional Network IP Config Dropdown */}
        {showNetworkConfig && (
          <View style={styles.configCard}>
            <Text style={styles.configTitle}>Backend Server Configuration</Text>
            <Text style={styles.configHelp}>
              Use 10.0.2.2 for Android Studio Emulator, or your Wi-Fi IP for a real phone:
            </Text>
            <View style={styles.configRow}>
              <TextInput
                style={styles.configInput}
                value={backendIp}
                onChangeText={setBackendIp}
                placeholder="192.168.x.x or 10.0.2.2"
                placeholderTextColor="#6b7280"
                autoCapitalize="none"
              />
              <TextInput
                style={[styles.configInput, { width: 70, flex: 0 }]}
                value={backendPort}
                onChangeText={setBackendPort}
                placeholder="8000"
                placeholderTextColor="#6b7280"
                keyboardType="numeric"
              />
            </View>
            <View style={styles.presetRow}>
              <TouchableOpacity
                style={styles.presetBtn}
                onPress={() => {
                  setBackendIp('10.0.2.2');
                  setStreamKey(Date.now());
                }}
              >
                <Text style={styles.presetBtnText}>Android Emulator (10.0.2.2)</Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={styles.presetBtn}
                onPress={() => {
                  setBackendIp('192.168.29.80');
                  setStreamKey(Date.now());
                }}
              >
                <Text style={styles.presetBtnText}>Wi-Fi LAN (192.168.29.80)</Text>
              </TouchableOpacity>
            </View>
          </View>
        )}

        {/* 1. User Input Section: Camera Source & Facility Address */}
        <View style={styles.card}>
          <Text style={styles.sectionHeader}>📹 CCTV CAMERA & FACILITY SETTINGS</Text>

          {/* Camera Input */}
          <Text style={styles.inputLabel}>CCTV IP Address / Stream URL:</Text>
          <View style={styles.inputRow}>
            <TextInput
              style={styles.textInput}
              value={cameraUrl}
              onChangeText={setCameraUrl}
              placeholder="rtsp://192.168.1.50:554/stream or 0"
              placeholderTextColor="#6b7280"
              autoCapitalize="none"
              autoCorrect={false}
            />
            <TouchableOpacity
              style={styles.connectButton}
              onPress={handleConnectCamera}
              disabled={isSwitchingCamera}
              activeOpacity={0.8}
            >
              {isSwitchingCamera ? (
                <ActivityIndicator size="small" color="#fff" />
              ) : (
                <Text style={styles.connectButtonText}>Connect</Text>
              )}
            </TouchableOpacity>
          </View>
          <Text style={styles.helperText}>
            💡 Type <Text style={styles.boldText}>0</Text> for laptop webcam, or paste RTSP/HTTP camera URL.
          </Text>

          {/* Address Input */}
          <Text style={[styles.inputLabel, { marginTop: 12 }]}>
            Preset Facility Address (Sent on SOS):
          </Text>
          <TextInput
            style={styles.textInput}
            value={facilityAddress}
            onChangeText={setFacilityAddress}
            placeholder="123 Main St, Apartment 4B"
            placeholderTextColor="#6b7280"
          />
        </View>

        {/* Active Emergency Danger Overlay Banner */}
        {isFireDetected && (
          <Animated.View
            style={[styles.alertBanner, { transform: [{ scale: pulseAnim }] }]}
          >
            <View style={styles.alertBannerHeader}>
              <Text style={styles.alertBannerIcon}>🚨</Text>
              <View style={{ flex: 1 }}>
                <Text style={styles.alertBannerTitle}>
                  CRITICAL FIRE DETECTED!
                </Text>
                <Text style={styles.alertBannerSubtitle}>
                  Hazard: {threatType} | Confidence: {confidence}% | {personCount} Occupant(s)
                </Text>
              </View>
            </View>
            <TouchableOpacity
              style={styles.standDownButton}
              onPress={handleStandDown}
            >
              <Text style={styles.standDownText}>MUTE / STAND DOWN</Text>
            </TouchableOpacity>
          </Animated.View>
        )}

        {/* 2. Middle Section: Live CCTV Feed */}
        <View style={styles.videoCard}>
          <View style={styles.videoHeader}>
            <View style={styles.liveIndicatorRow}>
              <View style={styles.liveRedDot} />
              <Text style={styles.liveFeedLabel}>LIVE SURVEILLANCE FEED</Text>
            </View>
            <Text style={styles.activeSourceTag} numberOfLines={1}>
              {activeSource}
            </Text>
          </View>

          {/* MJPEG Stream WebView Player */}
          <View style={styles.webviewWrapper}>
            <WebView
              key={streamKey}
              source={{ html: mjpegHtml }}
              style={styles.webview}
              scrollEnabled={false}
              allowsInlineMediaPlayback={true}
              mediaPlaybackRequiresUserAction={false}
            />
          </View>

          {/* Telemetry Strip */}
          <View style={styles.telemetryRow}>
            <View style={styles.telemetryItem}>
              <Text style={styles.telemetryLabel}>OCCUPANTS</Text>
              <Text style={styles.telemetryValue}>👥 {personCount}</Text>
            </View>
            <View style={styles.telemetryDivider} />
            <View style={styles.telemetryItem}>
              <Text style={styles.telemetryLabel}>THREAT STATUS</Text>
              <Text
                style={[
                  styles.telemetryValue,
                  { color: isFireDetected ? '#ef4444' : '#10b981' },
                ]}
              >
                {isFireDetected ? `🔥 ${confidence}%` : '🛡️ SAFE'}
              </Text>
            </View>
            <View style={styles.telemetryDivider} />
            <View style={styles.telemetryItem}>
              <Text style={styles.telemetryLabel}>DEMO MODE</Text>
              <Text style={[styles.telemetryValue, { color: '#f59e0b' }]}>
                LIGHTER ACTIVE
              </Text>
            </View>
          </View>
        </View>

        {/* 4. Emergency Action Section: Massive Red SOS Button */}
        <View style={styles.dispatchSection}>
          <TouchableOpacity
            style={[
              styles.dispatchButton,
              isFireDetected && styles.dispatchButtonActive,
            ]}
            onPress={handleDispatch}
            disabled={isDispatching}
            activeOpacity={0.85}
          >
            {isDispatching ? (
              <ActivityIndicator size="large" color="#ffffff" />
            ) : (
              <>
                <Text style={styles.dispatchIcon}>🚨</Text>
                <Text style={styles.dispatchButtonText}>
                  DISPATCH FIRE STATION
                </Text>
                <Text style={styles.dispatchSubtext}>
                  TRANSMIT EMERGENCY SOS & FACILITY ADDRESS
                </Text>
              </>
            )}
          </TouchableOpacity>
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: '#0b0f19',
  },
  safeAreaAlert: {
    backgroundColor: '#260404',
  },
  scrollContent: {
    padding: 14,
    paddingBottom: 36,
  },
  headerBar: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 14,
  },
  brandContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  brandIcon: {
    fontSize: 24,
  },
  brandTitle: {
    color: '#ffffff',
    fontSize: 17,
    fontWeight: '900',
    letterSpacing: 0.5,
  },
  brandSubtitle: {
    color: '#f97316',
    fontSize: 9,
    fontWeight: '800',
    letterSpacing: 1.2,
  },
  connectionBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 20,
    borderWidth: 1,
  },
  badgeConnected: {
    backgroundColor: 'rgba(16, 185, 129, 0.15)',
    borderColor: 'rgba(16, 185, 129, 0.35)',
  },
  badgeOffline: {
    backgroundColor: 'rgba(239, 68, 68, 0.15)',
    borderColor: 'rgba(239, 68, 68, 0.35)',
  },
  pulseIndicator: {
    width: 7,
    height: 7,
    borderRadius: 4,
  },
  connectionText: {
    color: '#ffffff',
    fontSize: 10,
    fontWeight: '800',
    fontFamily: 'monospace',
  },
  configGear: {
    fontSize: 12,
  },
  configCard: {
    backgroundColor: '#111827',
    borderRadius: 12,
    padding: 12,
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.12)',
    marginBottom: 12,
  },
  configTitle: {
    color: '#f3f4f6',
    fontSize: 12,
    fontWeight: '700',
    marginBottom: 4,
  },
  configHelp: {
    color: '#9ca3af',
    fontSize: 11,
    marginBottom: 8,
  },
  configRow: {
    flexDirection: 'row',
    gap: 8,
  },
  configInput: {
    flex: 1,
    backgroundColor: '#1f2937',
    borderWidth: 1,
    borderColor: '#374151',
    borderRadius: 8,
    color: '#ffffff',
    paddingHorizontal: 10,
    paddingVertical: 6,
    fontSize: 12,
  },
  presetRow: {
    flexDirection: 'row',
    gap: 8,
    marginTop: 8,
  },
  presetBtn: {
    flex: 1,
    backgroundColor: 'rgba(249, 115, 22, 0.15)',
    borderWidth: 1,
    borderColor: 'rgba(249, 115, 22, 0.4)',
    borderRadius: 6,
    paddingVertical: 6,
    paddingHorizontal: 8,
    alignItems: 'center',
  },
  presetBtnText: {
    color: '#fdba74',
    fontSize: 10,
    fontWeight: '700',
  },
  card: {
    backgroundColor: '#111827',
    borderRadius: 14,
    padding: 14,
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.08)',
    marginBottom: 14,
  },
  sectionHeader: {
    color: '#9ca3af',
    fontSize: 11,
    fontWeight: '800',
    letterSpacing: 1,
    marginBottom: 10,
  },
  inputLabel: {
    color: '#d1d5db',
    fontSize: 12,
    fontWeight: '700',
    marginBottom: 5,
  },
  inputRow: {
    flexDirection: 'row',
    gap: 8,
  },
  textInput: {
    flex: 1,
    backgroundColor: '#1f2937',
    borderWidth: 1,
    borderColor: '#374151',
    borderRadius: 8,
    color: '#ffffff',
    paddingHorizontal: 12,
    paddingVertical: 9,
    fontSize: 13,
  },
  connectButton: {
    backgroundColor: '#f97316',
    paddingHorizontal: 16,
    borderRadius: 8,
    justifyContent: 'center',
    alignItems: 'center',
  },
  connectButtonText: {
    color: '#ffffff',
    fontWeight: '800',
    fontSize: 13,
  },
  helperText: {
    color: '#6b7280',
    fontSize: 11,
    marginTop: 6,
  },
  boldText: {
    color: '#f97316',
    fontWeight: '700',
  },
  alertBanner: {
    backgroundColor: 'rgba(239, 68, 68, 0.22)',
    borderWidth: 2,
    borderColor: '#ef4444',
    borderRadius: 14,
    padding: 14,
    marginBottom: 14,
  },
  alertBannerHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    marginBottom: 10,
  },
  alertBannerIcon: {
    fontSize: 28,
  },
  alertBannerTitle: {
    color: '#ef4444',
    fontSize: 16,
    fontWeight: '900',
    letterSpacing: 0.5,
  },
  alertBannerSubtitle: {
    color: '#fecaca',
    fontSize: 12,
    marginTop: 2,
    fontWeight: '600',
  },
  standDownButton: {
    backgroundColor: 'rgba(239, 68, 68, 0.3)',
    borderWidth: 1,
    borderColor: '#ef4444',
    paddingVertical: 8,
    borderRadius: 8,
    alignItems: 'center',
  },
  standDownText: {
    color: '#ffffff',
    fontSize: 11,
    fontWeight: '800',
    letterSpacing: 0.8,
  },
  videoCard: {
    backgroundColor: '#000000',
    borderRadius: 14,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.12)',
    marginBottom: 16,
  },
  videoHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    backgroundColor: '#0e131f',
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderBottomWidth: 1,
    borderBottomColor: 'rgba(255, 255, 255, 0.08)',
  },
  liveIndicatorRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  liveRedDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: '#ef4444',
  },
  liveFeedLabel: {
    color: '#ffffff',
    fontSize: 11,
    fontWeight: '800',
    letterSpacing: 0.8,
  },
  activeSourceTag: {
    color: '#9ca3af',
    fontSize: 10,
    maxWidth: '50%',
  },
  webviewWrapper: {
    width: '100%',
    height: 230,
    backgroundColor: '#000000',
  },
  webview: {
    width: '100%',
    height: '100%',
    backgroundColor: '#000000',
  },
  telemetryRow: {
    flexDirection: 'row',
    backgroundColor: '#0e131f',
    paddingVertical: 10,
    borderTopWidth: 1,
    borderTopColor: 'rgba(255, 255, 255, 0.08)',
    justifyContent: 'space-around',
  },
  telemetryItem: {
    alignItems: 'center',
  },
  telemetryLabel: {
    color: '#6b7280',
    fontSize: 9,
    fontWeight: '800',
    letterSpacing: 0.8,
  },
  telemetryValue: {
    color: '#ffffff',
    fontSize: 12,
    fontWeight: '800',
    marginTop: 2,
  },
  telemetryDivider: {
    width: 1,
    backgroundColor: 'rgba(255, 255, 255, 0.08)',
  },
  dispatchSection: {
    marginTop: 4,
  },
  dispatchButton: {
    backgroundColor: '#dc2626',
    borderRadius: 16,
    paddingVertical: 18,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 2,
    borderColor: '#ef4444',
    shadowColor: '#ef4444',
    shadowOpacity: 0.45,
    shadowRadius: 10,
    elevation: 6,
  },
  dispatchButtonActive: {
    backgroundColor: '#b91c1c',
    borderColor: '#ffffff',
  },
  dispatchIcon: {
    fontSize: 32,
    marginBottom: 4,
  },
  dispatchButtonText: {
    color: '#ffffff',
    fontSize: 18,
    fontWeight: '900',
    letterSpacing: 1,
  },
  dispatchSubtext: {
    color: '#fca5a5',
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 1,
    marginTop: 3,
  },
});
