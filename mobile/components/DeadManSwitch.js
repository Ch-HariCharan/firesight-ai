import React from 'react';
import { View, Text, StyleSheet, TouchableOpacity, Image } from 'react-native';

export default function DeadManSwitch({
  status,
  countdown,
  personCount,
  confidence,
  threatType,
  snapshotUrl,
  backendUrl,
  onDisarm,
  onManualDispatch,
}) {
  const isEscalating = status === 'ESCALATING';
  const isDispatched = status === 'DISPATCHED';
  const isSafe = status === 'SAFE' || status === 'DISARMED';

  // Construct absolute snapshot image URI
  const fullSnapshotUri = snapshotUrl
    ? (snapshotUrl.startsWith('http') ? snapshotUrl : `${backendUrl}${snapshotUrl}`)
    : null;

  return (
    <View style={[
      styles.card,
      isEscalating && styles.cardEscalating,
      isDispatched && styles.cardDispatched,
      isSafe && styles.cardSafe,
    ]}>
      {/* Header Badge */}
      <View style={styles.cardHeader}>
        <View style={styles.headerLeft}>
          <Text style={styles.cardIcon}>
            {isEscalating ? '🚨' : isDispatched ? '🚒' : '🛡️'}
          </Text>
          <View>
            <Text style={styles.cardTitle}>
              {isEscalating
                ? "DEAD MAN'S SWITCH ENGAGED"
                : isDispatched
                ? 'EMERGENCY DISPATCHED'
                : 'SYSTEM STATUS: SAFE'}
            </Text>
            <Text style={styles.cardSubtitle}>
              {isEscalating
                ? 'Automated 911 Escalation in Progress'
                : isDispatched
                ? 'Twilio Emergency Transmission Completed'
                : 'Facility Monitored by Autonomous AI'}
            </Text>
          </View>
        </View>
      </View>

      {/* Main Escalating Crisis Content */}
      {isEscalating && (
        <View style={styles.escalatingContent}>
          {/* Circular Countdown Display */}
          <View style={styles.timerWrapper}>
            <View style={styles.timerCircle}>
              <Text style={styles.timerNumber}>{countdown}</Text>
              <Text style={styles.timerUnit}>SECONDS</Text>
            </View>
            <Text style={styles.timerHint}>Auto-dispatch to 911 if not cancelled</Text>
          </View>

          {/* Incident Telemetry Metrics */}
          <View style={styles.metricsRow}>
            <View style={styles.metricItem}>
              <Text style={styles.metricLabel}>PEOPLE AT RISK</Text>
              <Text style={styles.metricValue}>{personCount} Occupants</Text>
            </View>
            <View style={styles.metricDivider} />
            <View style={styles.metricItem}>
              <Text style={styles.metricLabel}>THREAT TYPE</Text>
              <Text style={[styles.metricValue, { color: '#ef4444' }]}>
                {threatType || 'Fire'} ({Math.round((confidence || 0.9) * 100)}%)
              </Text>
            </View>
          </View>

          {/* Snapshot Thumbnail Preview */}
          {fullSnapshotUri && (
            <View style={styles.snapshotContainer}>
              <Text style={styles.snapshotLabel}>AI Threat Snapshot Captured:</Text>
              <Image source={{ uri: fullSnapshotUri }} style={styles.snapshotImage} resizeMode="cover" />
            </View>
          )}

          {/* Critical Action Buttons */}
          <View style={styles.actionsContainer}>
            {/* Disarm False Alarm Button */}
            <TouchableOpacity style={styles.btnDisarm} onPress={onDisarm} activeOpacity={0.8}>
              <Text style={styles.btnDisarmText}>🛡️ FALSE ALARM / DISARM SWITCH</Text>
            </TouchableOpacity>

            {/* Immediate Manual Dispatch Button */}
            <TouchableOpacity style={styles.btnDispatch} onPress={onManualDispatch} activeOpacity={0.8}>
              <Text style={styles.btnDispatchText}>🚨 DISPATCH 911 / EMS NOW</Text>
            </TouchableOpacity>
          </View>
        </View>
      )}

      {/* Dispatched Confirmation State */}
      {isDispatched && (
        <View style={styles.dispatchedContent}>
          <Text style={styles.dispatchedTitle}>First Responders Alerted</Text>
          <Text style={styles.dispatchedDesc}>
            Twilio automated SMS and Emergency Voice Call were transmitted with facility telemetry and occupant counts.
          </Text>
          <TouchableOpacity style={styles.btnReset} onPress={onDisarm}>
            <Text style={styles.btnResetText}>Reset System to Safe</Text>
          </TouchableOpacity>
        </View>
      )}

      {/* Safe State Content */}
      {isSafe && (
        <View style={styles.safeContent}>
          <Text style={styles.safeDesc}>
            No thermal anomalies or fire signatures detected. Dead Man's Switch is in standby monitoring mode.
          </Text>
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: '#111827',
    borderRadius: 16,
    padding: 16,
    borderWidth: 1.5,
    borderColor: 'rgba(255, 255, 255, 0.08)',
    marginBottom: 16,
  },
  cardEscalating: {
    backgroundColor: '#180d12',
    borderColor: '#ef4444',
  },
  cardDispatched: {
    backgroundColor: '#160f1c',
    borderColor: '#a855f7',
  },
  cardSafe: {
    backgroundColor: '#0f172a',
    borderColor: 'rgba(16, 185, 129, 0.3)',
  },
  cardHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 12,
  },
  headerLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  cardIcon: {
    fontSize: 28,
  },
  cardTitle: {
    color: '#fff',
    fontSize: 15,
    fontWeight: '800',
    letterSpacing: 0.5,
  },
  cardSubtitle: {
    color: '#9ca3af',
    fontSize: 12,
    marginTop: 2,
  },
  escalatingContent: {
    alignItems: 'center',
    marginTop: 8,
  },
  timerWrapper: {
    alignItems: 'center',
    marginVertical: 12,
  },
  timerCircle: {
    width: 100,
    height: 100,
    borderRadius: 50,
    borderWidth: 3,
    borderColor: '#ef4444',
    backgroundColor: 'rgba(239, 68, 68, 0.15)',
    justifyContent: 'center',
    alignItems: 'center',
  },
  timerNumber: {
    color: '#ef4444',
    fontSize: 38,
    fontWeight: '900',
    fontFamily: 'monospace',
  },
  timerUnit: {
    color: '#fca5a5',
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 1,
  },
  timerHint: {
    color: '#f87171',
    fontSize: 12,
    marginTop: 8,
    fontWeight: '600',
  },
  metricsRow: {
    flexDirection: 'row',
    backgroundColor: 'rgba(255, 255, 255, 0.04)',
    borderRadius: 10,
    padding: 12,
    width: '100%',
    justifyContent: 'space-around',
    marginVertical: 10,
  },
  metricItem: {
    alignItems: 'center',
  },
  metricLabel: {
    color: '#9ca3af',
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 1,
  },
  metricValue: {
    color: '#f3f4f6',
    fontSize: 14,
    fontWeight: '700',
    marginTop: 4,
  },
  metricDivider: {
    width: 1,
    backgroundColor: 'rgba(255, 255, 255, 0.1)',
  },
  snapshotContainer: {
    width: '100%',
    marginVertical: 8,
  },
  snapshotLabel: {
    color: '#9ca3af',
    fontSize: 11,
    marginBottom: 6,
    fontWeight: '600',
  },
  snapshotImage: {
    width: '100%',
    height: 130,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.15)',
  },
  actionsContainer: {
    width: '100%',
    gap: 10,
    marginTop: 12,
  },
  btnDisarm: {
    backgroundColor: '#10b981',
    paddingVertical: 14,
    borderRadius: 10,
    alignItems: 'center',
    shadowColor: '#10b981',
    shadowOpacity: 0.3,
    shadowRadius: 6,
    elevation: 3,
  },
  btnDisarmText: {
    color: '#fff',
    fontSize: 13,
    fontWeight: '800',
    letterSpacing: 0.5,
  },
  btnDispatch: {
    backgroundColor: '#ef4444',
    paddingVertical: 14,
    borderRadius: 10,
    alignItems: 'center',
    shadowColor: '#ef4444',
    shadowOpacity: 0.4,
    shadowRadius: 6,
    elevation: 3,
  },
  btnDispatchText: {
    color: '#fff',
    fontSize: 13,
    fontWeight: '800',
    letterSpacing: 0.5,
  },
  dispatchedContent: {
    paddingVertical: 12,
    alignItems: 'center',
  },
  dispatchedTitle: {
    color: '#c084fc',
    fontSize: 16,
    fontWeight: '800',
    marginBottom: 6,
  },
  dispatchedDesc: {
    color: '#d1d5db',
    fontSize: 13,
    textAlign: 'center',
    lineHeight: 18,
    marginBottom: 14,
  },
  btnReset: {
    backgroundColor: 'rgba(168, 85, 247, 0.2)',
    borderWidth: 1,
    borderColor: '#a855f7',
    paddingVertical: 10,
    paddingHorizontal: 20,
    borderRadius: 8,
  },
  btnResetText: {
    color: '#fff',
    fontWeight: '700',
    fontSize: 13,
  },
  safeContent: {
    paddingVertical: 8,
  },
  safeDesc: {
    color: '#9ca3af',
    fontSize: 13,
    lineHeight: 18,
  },
});
