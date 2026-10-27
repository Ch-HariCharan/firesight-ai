import React, { useState, useEffect, useRef } from 'react';
import {
  StyleSheet,
  Text,
  View,
  SafeAreaView,
  ScrollView,
  StatusBar,
  TouchableOpacity,
  Alert,
  RefreshControl,
} from 'react-native';

import LiveStream from './components/LiveStream';
import DeadManSwitch from './components/DeadManSwitch';
import IncidentHistory from './components/IncidentHistory';
import SettingsModal from './components/SettingsModal';

const DEFAULT_BACKEND_URL = 'http://localhost:8000';

export default function App() {
  const [backendUrl, setBackendUrl] = useState(DEFAULT_BACKEND_URL);
  const [settingsVisible, setSettingsVisible] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  // System State Telemetry
  const [status, setStatus] = useState('SAFE'); // SAFE, ESCALATING, DISARMED, DISPATCHED
  const [countdown, setCountdown] = useState(60);
  const [activeThreat, setActiveThreat] = useState(false);
  const [threatType, setThreatType] = useState(null);
  const [confidence, setConfidence] = useState(0.0);
  const [personCount, setPersonCount] = useState(0);
  const [snapshotUrl, setSnapshotUrl] = useState(null);
  const [incidents, setIncidents] = useState([]);
  const [isConnected, setIsConnected] = useState(false);

  const wsRef = useRef(null);
  const streamUrl = `${backendUrl}/stream`;

  // Fetch status via HTTP API
  const fetchStatus = async () => {
    try {
      const resp = await fetch(`${backendUrl}/api/status`);
      if (resp.ok) {
        const data = await resp.json();
        applyState(data);
        setIsConnected(true);
      } else {
        setIsConnected(false);
      }
    } catch (e) {
      setIsConnected(false);
    }
  };

  // Fetch incident history
  const fetchIncidents = async () => {
    try {
      const resp = await fetch(`${backendUrl}/api/incidents`);
      if (resp.ok) {
        const data = await resp.json();
        setIncidents(data.incidents || []);
      }
    } catch (e) {}
  };

  const applyState = (data) => {
    if (!data) return;
    setStatus(data.status || 'SAFE');
    setCountdown(data.countdown_seconds ?? 60);
    setActiveThreat(Boolean(data.active_threat));
    setThreatType(data.threat_type || null);
    setConfidence(data.confidence || 0.0);
    setPersonCount(data.person_count || 0);
    setSnapshotUrl(data.latest_snapshot_url || null);
  };

  // Real-time WebSocket connection
  useEffect(() => {
    let reconnectTimeout = null;

    const connectWebSocket = () => {
      const wsUrl = backendUrl.replace(/^http/, 'ws') + '/ws';
      try {
        const ws = new WebSocket(wsUrl);
        wsRef.current = ws;

        ws.onopen = () => {
          setIsConnected(true);
        };

        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            applyState(data);
          } catch (e) {}
        };

        ws.onerror = () => {
          setIsConnected(false);
        };

        ws.onclose = () => {
          setIsConnected(false);
          // Try reconnecting after 3 seconds
          reconnectTimeout = setTimeout(connectWebSocket, 3000);
        };
      } catch (e) {
        setIsConnected(false);
      }
    };

    connectWebSocket();
    fetchStatus();
    fetchIncidents();

    // Polling fallback every 4 seconds for logs
    const interval = setInterval(() => {
      fetchStatus();
      fetchIncidents();
    }, 4000);

    return () => {
      if (wsRef.current) wsRef.current.close();
      if (reconnectTimeout) clearTimeout(reconnectTimeout);
      clearInterval(interval);
    };
  }, [backendUrl]);

  // Handle Disarm (False Alarm)
  const handleDisarm = async () => {
    try {
      const resp = await fetch(`${backendUrl}/api/cancel`, { method: 'POST' });
      if (resp.ok) {
        Alert.alert('Crisis Disarmed', "Dead Man's Switch cancelled. Emergency response stood down.");
        fetchStatus();
        fetchIncidents();
      }
    } catch (e) {
      Alert.alert('Error', 'Failed to communicate with Backend.');
    }
  };

  // Handle Manual Emergency Dispatch Override
  const handleManualDispatch = () => {
    Alert.alert(
      'CONFIRM EMERGENCY DISPATCH',
      'Are you sure you want to deploy Emergency Services (911) immediately? This bypasses the remaining Dead Man Switch timer.',
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'DISPATCH NOW',
          style: 'destructive',
          onPress: async () => {
            try {
              const resp = await fetch(`${backendUrl}/api/dispatch`, { method: 'POST' });
              if (resp.ok) {
                Alert.alert('Emergency Dispatched!', 'Twilio automated SMS and Emergency voice alert transmitted.');
                fetchStatus();
                fetchIncidents();
              }
            } catch (e) {
              Alert.alert('Error', 'Failed to transmit manual dispatch.');
            }
          },
        },
      ]
    );
  };

  const onRefresh = async () => {
    setRefreshing(true);
    await fetchStatus();
    await fetchIncidents();
    setRefreshing(false);
  };

  return (
    <SafeAreaView style={styles.safeArea}>
      <StatusBar barStyle="light-content" backgroundColor="#0b0f19" />

      {/* Top Header */}
      <View style={styles.header}>
        <View style={styles.headerBrand}>
          <Text style={styles.brandIcon}>🔥</Text>
          <View>
            <Text style={styles.brandTitle}>FIRESIGHT-AI</Text>
            <Text style={styles.brandSubtitle}>CRISIS COMMAND MOBILE</Text>
          </View>
        </View>

        <View style={styles.headerRight}>
          <View style={[styles.connectionDot, { backgroundColor: isConnected ? '#10b981' : '#ef4444' }]} />
          <TouchableOpacity style={styles.settingsBtn} onPress={() => setSettingsVisible(true)}>
            <Text style={styles.settingsIcon}>⚙️</Text>
          </TouchableOpacity>
        </View>
      </View>

      <ScrollView
        style={styles.scrollContainer}
        contentContainerStyle={styles.scrollContent}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#f97316" />}
      >
        {/* Tier 1 & 2 Live Video Stream */}
        <LiveStream
          streamUrl={streamUrl}
          isConnected={isConnected}
          onRefresh={fetchStatus}
        />

        {/* Dead Man's Switch Emergency Escalation Card */}
        <DeadManSwitch
          status={status}
          countdown={countdown}
          personCount={personCount}
          confidence={confidence}
          threatType={threatType}
          snapshotUrl={snapshotUrl}
          backendUrl={backendUrl}
          onDisarm={handleDisarm}
          onManualDispatch={handleManualDispatch}
        />

        {/* Incident History Logs */}
        <IncidentHistory incidents={incidents} backendUrl={backendUrl} />
      </ScrollView>

      {/* Settings Modal */}
      <SettingsModal
        visible={settingsVisible}
        onClose={() => setSettingsVisible(false)}
        backendUrl={backendUrl}
        onSaveUrl={(newUrl) => setBackendUrl(newUrl)}
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: '#0b0f19',
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
    borderBottomColor: 'rgba(255, 255, 255, 0.08)',
    backgroundColor: '#0b0f19',
  },
  headerBrand: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  brandIcon: {
    fontSize: 24,
  },
  brandTitle: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '900',
    letterSpacing: 0.5,
  },
  brandSubtitle: {
    color: '#f97316',
    fontSize: 9,
    fontWeight: '800',
    letterSpacing: 1.5,
  },
  headerRight: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  connectionDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
  },
  settingsBtn: {
    padding: 6,
    backgroundColor: 'rgba(255, 255, 255, 0.06)',
    borderRadius: 8,
  },
  settingsIcon: {
    fontSize: 16,
  },
  scrollContainer: {
    flex: 1,
  },
  scrollContent: {
    padding: 16,
  },
});
