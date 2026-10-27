import React from 'react';
import { View, Text, StyleSheet, FlatList, Image } from 'react-native';

export default function IncidentHistory({ incidents, backendUrl }) {
  if (!incidents || incidents.length === 0) {
    return (
      <View style={styles.emptyContainer}>
        <Text style={styles.emptyIcon}>📋</Text>
        <Text style={styles.emptyTitle}>No Recorded Incidents</Text>
        <Text style={styles.emptySubtitle}>All detected threats and dispatches will log here</Text>
      </View>
    );
  }

  const renderItem = ({ item }) => {
    const isDispatched = item.dispatch_status === 'DISPATCHED';
    const snapshotUri = item.snapshot_url
      ? (item.snapshot_url.startsWith('http') ? item.snapshot_url : `${backendUrl}${item.snapshot_url}`)
      : null;

    return (
      <View style={styles.incidentCard}>
        <View style={styles.cardTop}>
          <View>
            <Text style={styles.incidentTitle}>{item.threat_type} EVENT</Text>
            <Text style={styles.incidentTime}>{item.timestamp}</Text>
          </View>
          <View style={[
            styles.statusPill,
            isDispatched ? styles.pillDispatched : styles.pillDisarmed
          ]}>
            <Text style={styles.statusPillText}>{item.dispatch_status}</Text>
          </View>
        </View>

        <View style={styles.cardDetails}>
          <Text style={styles.detailText}>
            👥 <Text style={styles.bold}>{item.person_count}</Text> Occupants Present
          </Text>
          <Text style={styles.detailText}>
            🎯 <Text style={styles.bold}>{Math.round(item.confidence * 100)}%</Text> Confidence
          </Text>
        </View>

        {snapshotUri && (
          <Image source={{ uri: snapshotUri }} style={styles.thumbnail} resizeMode="cover" />
        )}

        {item.dispatch_details && (
          <Text style={styles.detailsLog} numberOfLines={2}>{item.dispatch_details}</Text>
        )}
      </View>
    );
  };

  return (
    <View style={styles.container}>
      <Text style={styles.sectionTitle}>INCIDENT DISPATCH LOGS</Text>
      <FlatList
        data={incidents}
        keyExtractor={(item) => item.id}
        renderItem={renderItem}
        scrollEnabled={false}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    marginTop: 8,
    marginBottom: 40,
  },
  sectionTitle: {
    color: '#9ca3af',
    fontSize: 12,
    fontWeight: '800',
    letterSpacing: 1,
    marginBottom: 10,
    paddingHorizontal: 4,
  },
  incidentCard: {
    backgroundColor: '#111827',
    borderRadius: 12,
    padding: 14,
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.06)',
    marginBottom: 10,
  },
  cardTop: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  incidentTitle: {
    color: '#f3f4f6',
    fontSize: 14,
    fontWeight: '700',
  },
  incidentTime: {
    color: '#6b7280',
    fontSize: 11,
    marginTop: 2,
  },
  statusPill: {
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 6,
  },
  pillDispatched: {
    backgroundColor: 'rgba(239, 68, 68, 0.2)',
    borderWidth: 1,
    borderColor: '#ef4444',
  },
  pillDisarmed: {
    backgroundColor: 'rgba(16, 185, 129, 0.2)',
    borderWidth: 1,
    borderColor: '#10b981',
  },
  statusPillText: {
    color: '#fff',
    fontSize: 10,
    fontWeight: '800',
  },
  cardDetails: {
    flexDirection: 'row',
    gap: 16,
    marginVertical: 6,
  },
  detailText: {
    color: '#9ca3af',
    fontSize: 12,
  },
  bold: {
    color: '#f3f4f6',
    fontWeight: '700',
  },
  thumbnail: {
    width: '100%',
    height: 100,
    borderRadius: 8,
    marginTop: 8,
  },
  detailsLog: {
    color: '#6b7280',
    fontSize: 11,
    marginTop: 8,
    fontStyle: 'italic',
  },
  emptyContainer: {
    alignItems: 'center',
    paddingVertical: 32,
    backgroundColor: '#111827',
    borderRadius: 12,
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.05)',
    marginBottom: 40,
  },
  emptyIcon: {
    fontSize: 32,
    marginBottom: 8,
  },
  emptyTitle: {
    color: '#9ca3af',
    fontSize: 14,
    fontWeight: '700',
  },
  emptySubtitle: {
    color: '#6b7280',
    fontSize: 12,
    marginTop: 2,
  },
});
