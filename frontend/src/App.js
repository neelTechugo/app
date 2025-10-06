import React, { useState, useRef, useEffect } from 'react';
import './App.css';
import { Button } from './components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from './components/ui/card';
import { Progress } from './components/ui/progress';
import { Badge } from './components/ui/badge';
import { Separator } from './components/ui/separator';
import { Upload, Music, Play, Pause, RotateCcw } from 'lucide-react';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Chord diagram component
const ChordDiagram = ({ chord }) => {
  // Guitar chord fingerings - simplified version
  const chordFingerings = {
    'C': { frets: [0, 1, 0, 2, 3, 0], fingers: ['', '1', '', '2', '3', ''] },
    'D': { frets: ['x', 'x', 0, 2, 3, 2], fingers: ['', '', '', '1', '3', '2'] },
    'E': { frets: [0, 2, 2, 1, 0, 0], fingers: ['', '2', '3', '1', '', ''] },
    'F': { frets: [1, 3, 3, 2, 1, 1], fingers: ['1', '3', '4', '2', '1', '1'] },
    'G': { frets: [3, 2, 0, 0, 3, 3], fingers: ['3', '2', '', '', '4', '4'] },
    'A': { frets: ['x', 0, 2, 2, 2, 0], fingers: ['', '', '1', '2', '3', ''] },
    'B': { frets: ['x', 2, 4, 4, 4, 2], fingers: ['', '1', '2', '3', '4', '1'] },
    'Am': { frets: ['x', 0, 2, 2, 1, 0], fingers: ['', '', '2', '3', '1', ''] },
    'Dm': { frets: ['x', 'x', 0, 2, 3, 1], fingers: ['', '', '', '2', '3', '1'] },
    'Em': { frets: [0, 2, 2, 0, 0, 0], fingers: ['', '2', '3', '', '', ''] },
    'N': { frets: ['x', 'x', 'x', 'x', 'x', 'x'], fingers: ['', '', '', '', '', ''] }
  };

  const chordData = chordFingerings[chord] || chordFingerings['N'];

  return (
    <div className="flex flex-col items-center p-4 bg-gradient-to-br from-amber-50 to-orange-50 rounded-lg border border-amber-200">
      <h3 className="text-lg font-semibold mb-2 text-amber-800">{chord === 'N' ? 'No Chord' : chord}</h3>
      <div className="relative">
        {/* Guitar fretboard */}
        <div className="grid grid-cols-6 gap-1">
          {chordData.frets.map((fret, index) => (
            <div key={index} className="flex flex-col items-center">
              <div className="text-xs text-gray-600 mb-1">{index + 1}</div>
              <div className="w-6 h-20 bg-amber-100 border-r border-amber-300 relative flex items-center justify-center">
                {fret !== 'x' && fret !== '' && (
                  <div 
                    className={`w-4 h-4 rounded-full ${
                      fret === 0 ? 'border-2 border-amber-600 bg-white' : 'bg-amber-600'
                    } flex items-center justify-center`}
                    style={{ marginTop: `${fret * 8}px` }}
                  >
                    <span className="text-xs text-white font-bold">
                      {chordData.fingers[index]}
                    </span>
                  </div>
                )}
                {fret === 'x' && (
                  <div className="absolute -top-2 text-red-500 font-bold text-sm">×</div>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

const App = () => {
  const [selectedFile, setSelectedFile] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysis, setAnalysis] = useState(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [currentChord, setCurrentChord] = useState(null);
  const audioRef = useRef(null);
  const fileInputRef = useRef(null);

  const handleFileSelect = (event) => {
    const file = event.target.files[0];
    if (file && file.type === 'audio/mpeg') {
      setSelectedFile(file);
      setAnalysis(null);
    } else {
      alert('Please select an MP3 file');
    }
  };

  const analyzeAudio = async () => {
    if (!selectedFile) return;

    setAnalyzing(true);
    const formData = new FormData();
    formData.append('file', selectedFile);

    try {
      const response = await axios.post(`${API}/analyze-audio`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });
      setAnalysis(response.data);
      
      // Create audio object URL for playback
      const audioUrl = URL.createObjectURL(selectedFile);
      if (audioRef.current) {
        audioRef.current.src = audioUrl;
      }
    } catch (error) {
      console.error('Analysis failed:', error);
      alert('Audio analysis failed. Please try again.');
    } finally {
      setAnalyzing(false);
    }
  };

  const togglePlayback = () => {
    if (audioRef.current) {
      if (isPlaying) {
        audioRef.current.pause();
      } else {
        audioRef.current.play();
      }
      setIsPlaying(!isPlaying);
    }
  };

  const resetPlayer = () => {
    if (audioRef.current) {
      audioRef.current.currentTime = 0;
      setCurrentTime(0);
      setIsPlaying(false);
      audioRef.current.pause();
    }
  };

  const handleTimeUpdate = () => {
    if (audioRef.current) {
      const time = audioRef.current.currentTime;
      setCurrentTime(time);
      
      // Find current chord based on timestamp
      if (analysis && analysis.chords) {
        const currentChordData = analysis.chords
          .reverse()
          .find(chord => chord.timestamp <= time);
        
        if (currentChordData) {
          setCurrentChord(currentChordData);
        }
      }
    }
  };

  const formatTime = (seconds) => {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  const progress = analysis ? (currentTime / analysis.duration) * 100 : 0;

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-amber-50 to-orange-50">
      <div className="container mx-auto px-4 py-8">
        {/* Header */}
        <div className="text-center mb-8">
          <h1 className="text-4xl font-bold bg-gradient-to-r from-amber-600 to-orange-600 bg-clip-text text-transparent mb-2">
            Music Key & Chord Detector
          </h1>
          <p className="text-slate-600 text-lg">
            Upload an MP3 file to detect its key and chord progression
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          {/* Upload Section */}
          <Card className="border-amber-200 shadow-lg">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-amber-700">
                <Upload className="w-5 h-5" />
                Upload Audio
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div 
                className="border-2 border-dashed border-amber-300 rounded-lg p-8 text-center hover:border-amber-400 transition-colors cursor-pointer"
                onClick={() => fileInputRef.current?.click()}
              >
                <Music className="w-12 h-12 mx-auto mb-4 text-amber-500" />
                <p className="text-slate-600 mb-2">
                  {selectedFile ? selectedFile.name : 'Click to select an MP3 file'}
                </p>
                <p className="text-sm text-slate-400">
                  Supports MP3 format only
                </p>
              </div>
              
              <input
                ref={fileInputRef}
                type="file"
                accept=".mp3,audio/mpeg"
                onChange={handleFileSelect}
                className="hidden"
              />
              
              <Button 
                onClick={analyzeAudio}
                disabled={!selectedFile || analyzing}
                className="w-full bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-600 hover:to-orange-600 text-white"
                data-testid="analyze-button"
              >
                {analyzing ? 'Analyzing...' : 'Analyze Audio'}
              </Button>
            </CardContent>
          </Card>

          {/* Results Section */}
          <Card className="border-amber-200 shadow-lg">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-amber-700">
                <Music className="w-5 h-5" />
                Analysis Results
              </CardTitle>
            </CardHeader>
            <CardContent>
              {analysis ? (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 gap-4">
                    <div className="text-center p-4 bg-gradient-to-br from-emerald-50 to-teal-50 rounded-lg border border-emerald-200">
                      <h3 className="text-sm font-medium text-emerald-700 mb-1">Key</h3>
                      <p className="text-2xl font-bold text-emerald-800" data-testid="detected-key">
                        {analysis.key}
                      </p>
                    </div>
                    <div className="text-center p-4 bg-gradient-to-br from-blue-50 to-indigo-50 rounded-lg border border-blue-200">
                      <h3 className="text-sm font-medium text-blue-700 mb-1">BPM</h3>
                      <p className="text-2xl font-bold text-blue-800" data-testid="detected-bpm">
                        {Math.round(analysis.bpm)}
                      </p>
                    </div>
                  </div>
                  
                  <Separator />
                  
                  {/* Audio Player */}
                  <div className="space-y-3">
                    <div className="flex items-center gap-4">
                      <Button
                        onClick={togglePlayback}
                        size="sm"
                        className="bg-gradient-to-r from-emerald-500 to-teal-500 hover:from-emerald-600 hover:to-teal-600 text-white"
                        data-testid="play-pause-button"
                      >
                        {isPlaying ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
                      </Button>
                      <Button
                        onClick={resetPlayer}
                        size="sm"
                        variant="outline"
                        data-testid="reset-button"
                      >
                        <RotateCcw className="w-4 h-4" />
                      </Button>
                      <div className="text-sm text-slate-600">
                        {formatTime(currentTime)} / {formatTime(analysis.duration)}
                      </div>
                    </div>
                    
                    <Progress value={progress} className="w-full" />
                    
                    <audio
                      ref={audioRef}
                      onTimeUpdate={handleTimeUpdate}
                      onEnded={() => setIsPlaying(false)}
                    />
                  </div>
                </div>
              ) : (
                <div className="text-center text-slate-500 py-8">
                  <Music className="w-16 h-16 mx-auto mb-4 text-slate-300" />
                  <p>Upload and analyze an MP3 file to see results</p>
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Current Chord Display */}
        {analysis && currentChord && (
          <Card className="mt-8 border-amber-200 shadow-lg">
            <CardHeader>
              <CardTitle className="text-center text-amber-700">
                Current Chord
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="flex justify-center" data-testid="chord-diagram">
                <ChordDiagram chord={currentChord.chord} />
              </div>
              <div className="text-center mt-4">
                <Badge variant="secondary" className="text-sm">
                  Confidence: {Math.round(currentChord.confidence * 100)}%
                </Badge>
              </div>
            </CardContent>
          </Card>
        )}

        {/* Chord Timeline */}
        {analysis && analysis.chords && analysis.chords.length > 0 && (
          <Card className="mt-8 border-amber-200 shadow-lg">
            <CardHeader>
              <CardTitle className="text-amber-700">Chord Timeline</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-2 max-h-64 overflow-y-auto" data-testid="chord-timeline">
                {analysis.chords.map((chord, index) => (
                  <div 
                    key={index}
                    className={`flex items-center justify-between p-3 rounded-lg border transition-colors ${
                      currentChord && Math.abs(currentChord.timestamp - chord.timestamp) < 0.1
                        ? 'bg-amber-100 border-amber-300'
                        : 'bg-slate-50 border-slate-200'
                    }`}
                  >
                    <div className="flex items-center gap-4">
                      <span className="text-sm font-mono text-slate-600">
                        {formatTime(chord.timestamp)}
                      </span>
                      <span className="font-semibold text-slate-800">
                        {chord.chord}
                      </span>
                    </div>
                    <Badge 
                      variant="outline" 
                      className="text-xs"
                    >
                      {Math.round(chord.confidence * 100)}%
                    </Badge>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
};

export default App;
