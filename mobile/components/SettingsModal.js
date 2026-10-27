import React, { useState } from 'react';
import { View, Text, StyleSheet, Modal, TextInput, TouchableOpacity, Alert } from 'react-native';

export default function SettingsModal({ visible, onClose, backendUrl, onSaveUrl }) {
  const [inputUrl, setInputUrl] = useState(backendUrl);
  const [testing, setTesting] = useState(false);

  const handleSave = () => {
    let formatted = inputUrl.trim();
    if (!formatted.startsWith('http')) {
      formatted = `http://${formatted}`;
    }
    onSaveUrl(formatted);
    onClose();
  };

  const testConnection = async () => {
    setTesting(true);
    let target = inputUrl.trim();
    if (!target.startsWith('http')) target = `http://${target}`;

    try {
      const resp = await fetch(`${target}/api/status`, { method: 'GET' });
      if (resp.ok) {
        Alert.alert('Connection Successful!', `Connected to FireSight-AI Backend at ${target}`);
      } else {
        Alert.alert('Connection Failed', `Backend returned status ${resp.status}`);
      }
    } catch (e) {
      Alert.alert('Connection Error', `Could not reach backend at ${target}. Check your IP and network.`);
    } finally {
      setTesting(false);
    }
  };

  return (
    <Modal visible={visible} transparent animationType="slide">
      <View style={styles.modalOverlay}>
        <View style={styles.modalContent}>
          <Text style={styles.modalTitle}>⚙️ Gateway Connection Settings</Text>
          <Text style={styles.modalSubtitle}>
            Configure the FastAPI Backend endpoint running on your network:
          </Text>

          <Text style={styles.inputLabel}>Backend Server URL:</Text>
          <TextInput
            style={styles.input}
            value={inputUrl}
            onChangeText={setInputUrl}
            placeholder="http://192.168.1.100:8000"
            placeholderTextColor="#6b7280"
            autoCapitalize="none"
            autoCorrect={false}
          />

          {/* Quick Presets */}
          <Text style={styles.presetTitle}>Quick Presets:</Text>
          <View style={styles.presetsRow}>
            <TouchableOpacity
              style={styles.presetBtn}
              onPress={() => setInputUrl('http://localhost:8000')}
            >
              <Text style={styles.presetBtnText}>localhost:8000</Text>
            </TouchableOpacity>
            <TouchableOpacity
              style={styles.presetBtn}
              onPress={() => setInputUrl('http://10.0.2.2:8000')}
            >
              <Text style={styles.presetBtnText}>Android Emulator</Text>
            </TouchableOpacity>
          </View>

          {/* Action Buttons */}
          <View style={styles.btnRow}>
            <TouchableOpacity style={styles.btnTest} onPress={testConnection} disabled={testing}>
              <Text style={styles.btnTestText}>{testing ? 'Testing...' : 'Test Connection'}</Text>
            </TouchableOpacity>
            <TouchableOpacity style={styles.btnSave} onPress={handleSave}>
              <Text style={styles.btnSaveText}>Save & Connect</Text>
            </TouchableOpacity>
          </View>

          <TouchableOpacity style={styles.btnClose} onPress={onClose}>
            <Text style={styles.btnCloseText}>Cancel</Text>
          </TouchableOpacity>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  modalOverlay: {
    flex: 1,
    backgroundColor: 'rgba(0, 0, 0, 0.75)',
    justifyContent: 'center',
    alignItems: 'center',
    padding: 20,
  },
  modalContent: {
    width: '100%',
    backgroundColor: '#111827',
    borderRadius: 16,
    padding: 20,
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.1)',
  },
  modalTitle: {
    color: '#fff',
    fontSize: 17,
    fontWeight: '800',
    marginBottom: 4,
  },
  modalSubtitle: {
    color: '#9ca3af',
    fontSize: 12,
    marginBottom: 16,
    lineHeight: 16,
  },
  inputLabel: {
    color: '#d1d5db',
    fontSize: 12,
    fontWeight: '700',
    marginBottom: 6,
  },
  input: {
    backgroundColor: '#1f2937',
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.1)',
    borderRadius: 8,
    color: '#fff',
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    marginBottom: 12,
  },
  presetTitle: {
    color: '#6b7280',
    fontSize: 11,
    fontWeight: '700',
    marginBottom: 6,
  },
  presetsRow: {
    flexDirection: 'row',
    gap: 8,
    marginBottom: 18,
  },
  presetBtn: {
    backgroundColor: 'rgba(255, 255, 255, 0.05)',
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 6,
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.08)',
  },
  presetBtnText: {
    color: '#9ca3af',
    fontSize: 11,
  },
  btnRow: {
    flexDirection: 'row',
    gap: 10,
    marginBottom: 10,
  },
  btnTest: {
    flex: 1,
    backgroundColor: '#374151',
    paddingVertical: 12,
    borderRadius: 8,
    alignItems: 'center',
  },
  btnTestText: {
    color: '#d1d5db',
    fontSize: 12,
    fontWeight: '700',
  },
  btnSave: {
    flex: 1,
    backgroundColor: '#f97316',
    paddingVertical: 12,
    borderRadius: 8,
    alignItems: 'center',
  },
  btnSaveText: {
    color: '#fff',
    fontSize: 12,
    fontWeight: '800',
  },
  btnClose: {
    alignItems: 'center',
    paddingVertical: 8,
  },
  btnCloseText: {
    color: '#9ca3af',
    fontSize: 13,
  },
});
