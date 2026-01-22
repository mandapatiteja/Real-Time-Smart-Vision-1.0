# Celebrity Recognition Setup Guide

## How to Add Celebrities to the Database

The face recognition system can identify celebrities if you add their reference images to the database.

### Steps:

1. **Create the face database directory** (if it doesn't exist):
   ```
   app/models/face_db/
   ```

2. **Add celebrity images**:
   - Find clear, front-facing photos of celebrities
   - Save them in the `app/models/face_db/` folder
   - Name format: `Celebrity_Name.jpg` (e.g., `Tom_Cruise.jpg`, `Taylor_Swift.jpg`)
   - Use underscores or spaces in names (they'll be formatted automatically)

3. **Image Requirements**:
   - Clear, front-facing photos work best
   - Good lighting
   - Face should be clearly visible
   - Recommended size: 200x200 to 800x800 pixels

### Example:
```
app/models/face_db/
  ├── Tom_Cruise.jpg
  ├── Taylor_Swift.jpg
  ├── Elon_Musk.jpg
  └── ...
```

### How It Works:
- When a face is detected in an uploaded image, the system compares it against all images in the `face_db` folder
- If a match is found (with >60% confidence), it identifies the person as that celebrity
- Wikipedia information is automatically fetched for recognized celebrities

### Current Status:
- The system will always show face information (age, gender, emotion) even if no celebrity match is found
- Celebrity recognition only works if you have images in the `face_db` folder
- The system will show helpful messages about the database status




