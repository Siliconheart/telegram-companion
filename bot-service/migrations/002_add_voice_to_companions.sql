-- Migration 002: Add voice column to companion_profiles
BEGIN;

ALTER TABLE companion_profiles 
ADD COLUMN IF NOT EXISTS voice VARCHAR(100) DEFAULT 'Ana Florence',
ADD COLUMN IF NOT EXISTS voice_language VARCHAR(10) DEFAULT 'en';

-- Update existing companions with appropriate voices
UPDATE companion_profiles SET 
    voice = 'Nova Hogarth',
    voice_language = 'en'
WHERE profile_name = 'cheerful_tavern_keeper';

UPDATE companion_profiles SET 
    voice = 'Dmitry'  -- Will need a Russian voice
    voice_language = 'ru'
WHERE profile_name = 'russian_philosopher';

UPDATE companion_profiles SET 
    voice = 'Andrew Chipper',
    voice_language = 'en'
WHERE profile_name = 'futuristic_ai_friend';

COMMIT;
