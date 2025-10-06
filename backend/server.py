from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
import uuid
from datetime import datetime, timezone
import librosa
import numpy as np
import aubio
from pydub import AudioSegment
import io
import tempfile
import math

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Audio Analysis Models
class ChordData(BaseModel):
    timestamp: float
    chord: str
    confidence: float

class AudioAnalysisResult(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    filename: str
    key: str
    bpm: float
    chords: List[ChordData]
    duration: float
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class AudioAnalysisResponse(BaseModel):
    id: str
    filename: str
    key: str
    bpm: float
    chords: List[ChordData]
    duration: float

# Define Models
class StatusCheck(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class StatusCheckCreate(BaseModel):
    client_name: str

# Audio Analysis Functions
def detect_key(y, sr):
    """Detect the musical key of the audio"""
    try:
        # Use chromagram to detect key
        chroma = librosa.feature.chroma_stft(y=y, sr=sr)
        chroma_mean = np.mean(chroma, axis=1)
        
        # Key profiles for major and minor keys
        major_profile = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
        minor_profile = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
        
        # Normalize profiles
        major_profile = major_profile / np.linalg.norm(major_profile)
        minor_profile = minor_profile / np.linalg.norm(minor_profile)
        
        # Key names
        keys = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
        
        best_correlation = -1
        detected_key = 'C major'
        
        # Test all major keys
        for i in range(12):
            shifted_profile = np.roll(major_profile, i)
            correlation = np.corrcoef(chroma_mean, shifted_profile)[0, 1]
            if correlation > best_correlation:
                best_correlation = correlation
                detected_key = f"{keys[i]} major"
        
        # Test all minor keys
        for i in range(12):
            shifted_profile = np.roll(minor_profile, i)
            correlation = np.corrcoef(chroma_mean, shifted_profile)[0, 1]
            if correlation > best_correlation:
                best_correlation = correlation
                detected_key = f"{keys[i]} minor"
        
        return detected_key
    except Exception as e:
        print(f"Key detection error: {e}")
        return "C major"

def detect_bpm(y, sr):
    """Detect BPM using librosa"""
    try:
        tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
        return float(tempo)
    except Exception as e:
        print(f"BPM detection error: {e}")
        return 120.0

def detect_chords(y, sr, duration):
    """Detect chords throughout the audio"""
    try:
        # Chord templates for major and minor chords
        chord_templates = {
            'C': [1, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0],
            'C#': [0, 1, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0],
            'D': [0, 0, 1, 0, 0, 0, 1, 0, 0, 1, 0, 0],
            'D#': [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1, 0],
            'E': [0, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1],
            'F': [1, 0, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0],
            'F#': [0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 1, 0],
            'G': [0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 1],
            'G#': [1, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0],
            'A': [0, 1, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0],
            'A#': [0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 1, 0],
            'B': [0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 1],
            'Cm': [1, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0],
            'C#m': [0, 1, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0],
            'Dm': [0, 0, 1, 0, 0, 1, 0, 0, 0, 1, 0, 0],
            'D#m': [0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 1, 0],
            'Em': [0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 1],
            'Fm': [1, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0],
            'F#m': [0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0],
            'Gm': [0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 0],
            'G#m': [0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1],
            'Am': [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0],
            'A#m': [0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0],
            'Bm': [0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 1]
        }
        
        # Get chromagram with higher time resolution
        hop_length = 512
        chroma = librosa.feature.chroma_stft(y=y, sr=sr, hop_length=hop_length)
        
        # Time axis
        times = librosa.frames_to_time(np.arange(chroma.shape[1]), sr=sr, hop_length=hop_length)
        
        chords = []
        
        # Analyze chords in segments
        segment_length = int(sr * 2)  # 2-second segments
        hop_size = int(sr * 0.5)  # 0.5-second hop
        
        for start in range(0, len(y) - segment_length, hop_size):
            end = start + segment_length
            segment = y[start:end]
            
            # Get chroma for this segment
            seg_chroma = librosa.feature.chroma_stft(y=segment, sr=sr)
            seg_chroma_mean = np.mean(seg_chroma, axis=1)
            
            # Find best matching chord
            best_chord = 'N'
            best_score = -1
            
            for chord_name, template in chord_templates.items():
                template = np.array(template)
                correlation = np.corrcoef(seg_chroma_mean, template)[0, 1]
                if not np.isnan(correlation) and correlation > best_score:
                    best_score = correlation
                    best_chord = chord_name
            
            timestamp = start / sr
            confidence = max(0.0, min(1.0, best_score)) if not np.isnan(best_score) else 0.0
            
            chords.append(ChordData(
                timestamp=timestamp,
                chord=best_chord,
                confidence=confidence
            ))
        
        return chords
    except Exception as e:
        print(f"Chord detection error: {e}")
        return [ChordData(timestamp=0.0, chord='C', confidence=0.5)]

def prepare_for_mongo(data):
    """Prepare data for MongoDB storage"""
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, datetime):
                data[key] = value.isoformat()
            elif isinstance(value, list):
                data[key] = [prepare_for_mongo(item) if isinstance(item, dict) else item for item in value]
    return data

def parse_from_mongo(item):
    """Parse data from MongoDB"""
    if isinstance(item.get('created_at'), str):
        item['created_at'] = datetime.fromisoformat(item['created_at'])
    return item

# API Routes
@api_router.get("/")
async def root():
    return {"message": "Music Analysis API"}

@api_router.post("/analyze-audio", response_model=AudioAnalysisResponse)
async def analyze_audio(file: UploadFile = File(...)):
    """Analyze uploaded MP3 file for key, BPM, and chords"""
    
    # Validate file type
    if not file.filename.lower().endswith('.mp3'):
        raise HTTPException(status_code=400, detail="Only MP3 files are supported")
    
    try:
        # Read file content
        contents = await file.read()
        
        # Create temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as tmp_file:
            tmp_file.write(contents)
            tmp_file_path = tmp_file.name
        
        try:
            # Load audio with librosa
            y, sr = librosa.load(tmp_file_path, sr=None)
            duration = librosa.get_duration(y=y, sr=sr)
            
            # Perform analysis
            detected_key = detect_key(y, sr)
            detected_bpm = detect_bpm(y, sr)
            detected_chords = detect_chords(y, sr, duration)
            
            # Create analysis result
            analysis_result = AudioAnalysisResult(
                filename=file.filename,
                key=detected_key,
                bpm=detected_bpm,
                chords=detected_chords,
                duration=duration
            )
            
            # Store in MongoDB
            result_dict = analysis_result.dict()
            result_dict = prepare_for_mongo(result_dict)
            await db.audio_analyses.insert_one(result_dict)
            
            # Return response
            return AudioAnalysisResponse(
                id=analysis_result.id,
                filename=analysis_result.filename,
                key=analysis_result.key,
                bpm=analysis_result.bpm,
                chords=analysis_result.chords,
                duration=analysis_result.duration
            )
            
        finally:
            # Clean up temporary file
            os.unlink(tmp_file_path)
            
    except Exception as e:
        print(f"Analysis error: {e}")
        raise HTTPException(status_code=500, detail=f"Audio analysis failed: {str(e)}")

@api_router.get("/analyses", response_model=List[AudioAnalysisResponse])
async def get_analyses():
    """Get all audio analyses"""
    try:
        analyses = await db.audio_analyses.find().to_list(100)
        return [AudioAnalysisResponse(
            id=analysis['id'],
            filename=analysis['filename'],
            key=analysis['key'],
            bpm=analysis['bpm'],
            chords=[ChordData(**chord) for chord in analysis['chords']],
            duration=analysis['duration']
        ) for analysis in analyses]
    except Exception as e:
        print(f"Error fetching analyses: {e}")
        return []

@api_router.get("/analyses/{analysis_id}", response_model=AudioAnalysisResponse)
async def get_analysis(analysis_id: str):
    """Get specific analysis by ID"""
    try:
        analysis = await db.audio_analyses.find_one({"id": analysis_id})
        if not analysis:
            raise HTTPException(status_code=404, detail="Analysis not found")
        
        return AudioAnalysisResponse(
            id=analysis['id'],
            filename=analysis['filename'],
            key=analysis['key'],
            bpm=analysis['bpm'],
            chords=[ChordData(**chord) for chord in analysis['chords']],
            duration=analysis['duration']
        )
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error fetching analysis: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch analysis")

# Legacy status endpoints
@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    status_dict = input.dict()
    status_obj = StatusCheck(**status_dict)
    _ = await db.status_checks.insert_one(status_obj.dict())
    return status_obj

@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    status_checks = await db.status_checks.find().to_list(1000)
    return [StatusCheck(**status_check) for status_check in status_checks]

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
