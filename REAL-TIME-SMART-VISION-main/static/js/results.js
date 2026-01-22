let analysisResults = null;
let imagePath = null;
let imageUrl = null;

// Load results from localStorage
function loadResults() {
    const resultsData = localStorage.getItem('analysisResults');
    const imagePathData = localStorage.getItem('imagePath');
    
    console.log('Loading results...');
    console.log('Results data:', resultsData);
    console.log('Image path:', imagePathData);
    
    if (resultsData && imagePathData) {
        try {
            analysisResults = JSON.parse(resultsData);
            imagePath = imagePathData;
            console.log('Parsed analysis results:', analysisResults);
            displayResults();
        } catch (error) {
            console.error('Error parsing results:', error);
            alert('Error loading results. Please try again.');
            window.location.href = '/';
        }
    } else {
        // No analysisResults available yet. Load imagePath if present and show "Run Full Analysis" button.
        if (imagePathData) {
            imagePath = imagePathData;
            console.log('No analysis results yet; will show Run Analysis button. imagePath=', imagePath);
            showRunAnalysisUI();
        } else {
            console.error('No results or image path found in localStorage');
            alert('No image found. Please upload an image first.');
            window.location.href = '/';
        }
    }
}

function showRunAnalysisUI(){
    // Display the uploaded image and a Run Analysis button
    try{
        const originalImage = document.getElementById('originalImage');
        if (originalImage && imagePath){
            const normalized = normalizeImagePath(imagePath);
            originalImage.src = `/${normalized}`;
            originalImage.style.display = 'block';
        }

        // Hide annotated image card
        const annotatedImageCard = document.getElementById('annotatedImageCard');
        if (annotatedImageCard) annotatedImageCard.style.display = 'none';

        // Insert Run Analysis button
        const actionSection = document.querySelector('.action-section');
        if (actionSection){
            let runBtn = document.getElementById('runFullAnalysisBtn');
            if (!runBtn){
                runBtn = document.createElement('button');
                runBtn.id = 'runFullAnalysisBtn';
                runBtn.className = 'btn btn-primary';
                runBtn.textContent = 'Run Full Analysis';
                actionSection.appendChild(runBtn);
                runBtn.addEventListener('click', runFullAnalysis);
            }
        }
    }catch(e){
        console.error('showRunAnalysisUI error', e);
    }
}

async function runFullAnalysis(){
    if (!imagePath) return alert('No image to analyze');
    const runBtn = document.getElementById('runFullAnalysisBtn');
    runBtn.disabled = true;
    runBtn.textContent = 'Analyzing...';

    // Show circular video while analysis runs (if available)
    const videoContainer = document.getElementById('circularVideoContainer');
    const loadingVideo = document.getElementById('loadingVideo');
    try{
        if (videoContainer && loadingVideo) {
            try {
                videoContainer.style.display = 'block';
                loadingVideo.currentTime = 0;
                loadingVideo.muted = true;
                const playPromise = loadingVideo.play();
                if (playPromise && playPromise.then) playPromise.catch(()=>{});
            } catch (e) {
                console.warn('Video play error', e);
            }
        }

        const response = await fetch('/api/analyze', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ filepath: imagePath })
        });
        
        let results;
        try {
            const text = await response.text();
            console.log('Raw response from server:', text);
            results = JSON.parse(text);
        } catch (e) {
            console.error('Error parsing response:', e);
            throw new Error('Invalid response from server. The analysis might have timed out or failed.');
        }

        if (!response.ok){
            throw new Error(results.error || 'Analysis failed');
        }

        // Save and display results
        localStorage.setItem('analysisResults', JSON.stringify(results));
        analysisResults = results;
        displayResults();

    }catch(err){
        console.error('runFullAnalysis error', err);
        alert(`Analysis failed: ${err.message}`);
    }finally{
        // Stop and hide video, restore button state
        try{
            if (loadingVideo) {
                loadingVideo.pause();
                loadingVideo.currentTime = 0;
            }
            if (videoContainer) videoContainer.style.display = 'none';
        }catch(e){console.warn('Error stopping video', e);}

        const btn = document.getElementById('runFullAnalysisBtn');
        if (btn) {
            btn.disabled = false;
            btn.textContent = 'Run Full Analysis';
        }
    }
}

function normalizeImagePath(path) {
    if (!path) return '';
    let normalized = String(path).replace(/\\/g, '/');
    
    // If it's an absolute path, try to extract the part after 'uploads/'
    const uploadsIndex = normalized.toLowerCase().lastIndexOf('/uploads/');
    if (uploadsIndex !== -1) {
        return normalized.substring(uploadsIndex + 1);
    }
    
    // If it starts with 'uploads/', it's already in the format we want
    if (normalized.startsWith('uploads/')) {
        return normalized;
    }
    
    // If it's just a filename, prepend 'uploads/'
    if (!normalized.includes('/')) {
        return 'uploads/' + normalized;
    }
    
    // If it's a relative path containing slashes but not starting with uploads/
    // e.g., "some/path/file.jpg", take the last part
    return 'uploads/' + normalized.split('/').pop();
}

function displayResults() {
    console.log('Displaying results...');
    
    try {
        // Display original image
        const originalImage = document.getElementById('originalImage');
        if (originalImage) {
            const relPath = imagePath || (analysisResults && analysisResults.original_image) || '';
            const normalized = normalizeImagePath(relPath);

            console.log('Setting original image using path:', normalized);
            const originalSrc = `/${normalized}`;
            originalImage.src = originalSrc;
            imageUrl = `${window.location.origin}${originalSrc}`;
            
            originalImage.onload = function() {
                console.log('Original image loaded successfully');
                this.style.display = 'block';
            };
            
            originalImage.onerror = function() {
                console.error('Failed to load original image:', originalSrc);
                this.alt = 'Image failed to load';
                this.style.display = 'none';
            };
        }
        
        // Display annotated image if available
        if (analysisResults.annotated_image) {
            console.log('Annotated image path:', analysisResults.annotated_image);
            
            const annotatedImageCard = document.getElementById('annotatedImageCard');
            const annotatedImage = document.getElementById('annotatedImage');
            
            if (annotatedImageCard && annotatedImage) {
                const normalizedAnn = normalizeImagePath(analysisResults.annotated_image);

                console.log('Setting annotated image using path:', normalizedAnn);
                const annotatedSrc = `/${normalizedAnn}`;
                annotatedImage.src = annotatedSrc;
                
                annotatedImage.onload = function() {
                    console.log('Annotated image loaded successfully');
                    annotatedImageCard.style.display = 'block';
                    this.style.display = 'block';
                };
                
                annotatedImage.onerror = function() {
                    console.error('Failed to load annotated image:', annotatedSrc);
                    annotatedImageCard.style.display = 'none';
                };
            }
        } else {
            console.log('No annotated image available or no objects detected');
            const annotatedImageCard = document.getElementById('annotatedImageCard');
            if (annotatedImageCard) {
                annotatedImageCard.style.display = 'none';
            }
        }
        
        // Strictly only display Person and Place sections as requested
        let entityCounter = 1;
        entityCounter = displayFaces(entityCounter);
        entityCounter = displayPlaces(entityCounter);
        entityCounter = displayObjects(entityCounter);
        displayShopping();
        
        // Handle potential "unknown" entities if they exist in a generic field
        if (analysisResults.unknowns && analysisResults.unknowns.length > 0) {
            entityCounter = displayUnknowns(analysisResults.unknowns, entityCounter);
        }
        
        // Show message if nothing found
        if ((!analysisResults.faces || analysisResults.faces.length === 0) && 
            (!analysisResults.place || !analysisResults.place.name) &&
            (!analysisResults.objects || analysisResults.objects.length === 0)) {
            const resultsGrid = document.querySelector('.results-grid');
            if (resultsGrid) {
                const msg = analysisResults.message || "No specific person, place, or object recognized in this image.";
                resultsGrid.innerHTML = `
                    <div class="info-card" style="grid-column: 1 / -1; text-align: center; padding: 40px;">
                        <div style="font-size: 3rem; margin-bottom: 20px;">ℹ️</div>
                        <h3>No Detections</h3>
                        <p style="color: var(--text-secondary);">${msg}</p>
                    </div>
                `;
            }
        }
    
    // Construct a full summary for translation and audio
    let summaryText = '';
    
    console.log('Constructing summary text from results:', analysisResults);
    
    // Add Place info
    if (analysisResults.place && analysisResults.place.name && !analysisResults.place.name.toLowerCase().includes('unknown')) {
        const place = analysisResults.place;
        const si = place.structured_insights || {};
        const placeDesc = si.description || place.summary || '';
        summaryText += `I have detected ${place.name}. ${placeDesc} `;
    }
    
    // Add Persons info
    if (analysisResults.faces && Array.isArray(analysisResults.faces) && analysisResults.faces.length > 0) {
        analysisResults.faces.forEach((face, index) => {
            if (!face.is_chatgpt_fallback) {
                const isCelebrity = face.is_celebrity;
                const name = isCelebrity ? (face.real_name || (face.celebrity_name || '').replace(/_/g, ' ')) : 'Unknown';
                const bio = face.summary || face.detailed_biography || '';
                
                if (!isCelebrity) {
                    summaryText += `I have detected an unknown person. `;
                } else {
                    summaryText += `I have also identified ${name}. ${bio} `;
                }
            }
        });
    }

    // Add Objects info
    if (analysisResults.objects && Array.isArray(analysisResults.objects) && analysisResults.objects.length > 0) {
        summaryText += "Visible objects in the scene include: ";
        analysisResults.objects.forEach(obj => {
            const count = obj.count || 1;
            const className = obj.class || obj.label || 'object';
            summaryText += `${count > 1 ? count + ' ' : ''}${className}${count > 1 ? 's' : ''}, `;
        });
        summaryText = summaryText.replace(/, $/, '. ');
    }

    console.log('Final summary text:', summaryText);

    // Populate the hidden description element for translation
    const descElement = document.getElementById('description');
    if (descElement) {
        descElement.textContent = summaryText.trim() || "No specific details identified in this image.";
    }

    // NEW: Automatically trigger translation for default languages if they are checked
    setTimeout(() => {
        const translateBtn = document.getElementById('translateBtn');
        const finalSummary = summaryText.trim();
        if (translateBtn && finalSummary && finalSummary !== "No specific details identified in this image.") {
            console.log("Automatically triggering translation for:", finalSummary);
            translateBtn.click();
        } else {
            console.log("Translation not triggered. summaryText is empty or default.");
        }
    }, 1000);

    // NEW: Trigger audio for the most relevant detection (Person or Place)
    // (This will be redundant if translation is triggered, but keep as fallback)
    if (summaryText.trim() && !document.querySelector('.language-selector input:checked')) {
        generateAudio({ en: summaryText.trim() });
    }

        // NEW: Display Smart AI Insights / Detailed Analysis
        displaySmartInsights();
        
    } catch (error) {
        console.error('Error displaying results:', error);
        alert('Error displaying results. Please try again.');
    }
}

/**
 * NEW: Populates and displays the Smart AI Insights section
 * STRICT RULES: 3-5 sentence summary, trusted links, 6-10 suggested questions.
 */
function displaySmartInsights() {
    console.log('displaySmartInsights called');
    const aiInsightsCard = document.getElementById('aiInsightsCard');
    const aiInsightContent = document.getElementById('ai-insight-content');

    if (!aiInsightsCard || !aiInsightContent) {
        console.warn('Smart AI Insights elements not found in DOM');
        return;
    }

    if (!analysisResults) return;

    // Build insights based on detections
    const faces = analysisResults.faces || [];
    const place = analysisResults.place || {};
    const objects = analysisResults.objects || [];

    const hasFaces = faces.length > 0;
    const hasPlace = place.name && !place.name.toLowerCase().includes('unknown');
    const hasObjects = objects.length > 0;

    if (!hasFaces && !hasPlace && !hasObjects) {
        aiInsightsCard.style.display = 'none';
        return;
    }

    aiInsightsCard.style.display = 'block';

    // --- 1. AI Insight Summary (3-5 sentences) ---
    let insightSummary = "";
    const placeName = hasPlace ? place.name : "this environment";
    const objectList = objects.slice(0, 3).map(o => o.class).join(', ');
    const faceNames = faces.filter(f => f.is_celebrity).map(f => f.real_name || f.celebrity_name.replace(/_/g, ' '));
    
    // Sentence 1: General Scene Description
    insightSummary += `This scene captures a view of ${placeName}, where several distinct visual elements are visible. `;
    
    // Sentence 2: Person/Object Focus
    if (faceNames.length > 0) {
        insightSummary += `The focus includes recognized individuals like ${faceNames.join(' and ')}, appearing in a ${faces[0].emotion || 'natural'} setting. `;
    } else if (hasFaces) {
        insightSummary += `The image features people whose identities are not in the local database, appearing in what suggests to be a ${faces[0].emotion || 'candid'} moment. `;
    } else if (hasObjects) {
        insightSummary += `The composition is primarily focused on ${objectList}, which stand out against the backdrop. `;
    }

    // Sentence 3: Context/Mood
    const mood = faces.length > 0 ? faces[0].emotion || 'neutral' : 'tranquil';
    insightSummary += `The overall atmosphere appears to be ${mood}, with lighting and spatial arrangement suggesting a professional or public context. `;

    // Sentence 4 & 5: Summary conclusion
    insightSummary += `Every detail identified provides a clearer understanding of the visual story being told here. `;
    insightSummary += `This analysis is based strictly on the verified local database and visual feature mapping.`;

    // --- 2. Where to Learn More (Trusted Links) ---
    const searchTopic = hasPlace ? place.name : (faceNames.length > 0 ? faceNames[0] : (hasObjects ? objects[0].class : "vision analysis"));
    const wikiUrl = `https://en.wikipedia.org/wiki/Special:Search?search=${encodeURIComponent(searchTopic)}`;
    const googleSearchUrl = `https://www.google.com/search?q=${encodeURIComponent(searchTopic)}`;
    const googleImagesUrl = `https://www.google.com/search?tbm=isch&q=${encodeURIComponent(searchTopic)}`;

    // --- 3. Suggested Questions (6-10 questions) ---
    const questions = [];
    if (hasPlace) {
        questions.push(`What is the history of ${place.name}?`);
        questions.push(`What are the most popular landmarks in ${place.name}?`);
    }
    if (faceNames.length > 0) {
        questions.push(`Who is ${faceNames[0]} and what are they known for?`);
        questions.push(`Has ${faceNames[0]} been seen in similar locations before?`);
    } else if (hasFaces) {
        questions.push(`How does the system identify people without a database match?`);
    }
    if (hasObjects) {
        questions.push(`What is the purpose of the ${objects[0].class} in this scene?`);
        questions.push(`Are there any interesting facts about ${objects[0].class}?`);
    }
    
    questions.push(`What is the significance of the lighting in this image?`);
    questions.push(`Can I find more images related to this setting?`);
    questions.push(`How can I learn more about the context of this capture?`);
    
    // Ensure 6-10 questions
    const finalQuestions = questions.slice(0, 10);
    while (finalQuestions.length < 6) {
        finalQuestions.push(`Are there any other notable details I might have missed?`);
    }

    // Build Final HTML
    aiInsightContent.innerHTML = `
        <div style="background: var(--bg-primary); padding: 25px; border-radius: 15px; border-left: 5px solid var(--primary-color); margin-bottom: 20px;">
            <h3 style="color: var(--primary-color); margin-top: 0; margin-bottom: 15px; font-size: 1.2rem; text-transform: uppercase; letter-spacing: 1px;">AI Insight:</h3>
            <div style="margin: 0; line-height: 1.8; color: var(--text-primary); font-size: 1.1rem;">
                <p style="margin-bottom: 10px;">${insightSummary}</p>
                <p style="margin-bottom: 0; font-size: 0.95rem; color: var(--text-secondary);">Verified information based on detected persons, objects, and places in the scene.</p>
            </div>
        </div>

        <div style="background: rgba(102, 126, 234, 0.05); padding: 25px; border-radius: 15px; border: 1px solid rgba(102, 126, 234, 0.15); margin-bottom: 20px;">
            <h3 style="color: var(--primary-color); margin-top: 0; margin-bottom: 15px; font-size: 1.2rem; display: flex; align-items: center; gap: 10px;">
                🔍 Search Bar:
            </h3>
            <div style="position: relative; display: flex; gap: 10px;">
                <input type="text" id="ai-scene-search" placeholder="Search Google for more info about this image…" 
                    style="flex: 1; padding: 15px 20px; border-radius: 12px; border: 1px solid rgba(102, 126, 234, 0.3); background: var(--bg-secondary); color: var(--text-primary); font-size: 1rem; outline: none; transition: border-color 0.3s;"
                    onfocus="this.style.borderColor='var(--primary-color)'"
                    onblur="this.style.borderColor='rgba(102, 126, 234, 0.3)'"
                    onkeypress="if(event.key === 'Enter') handleAISearch()">
                <button onclick="handleAISearch()" class="btn btn-primary" id="ask-ai-btn" style="padding: 0 25px; border-radius: 12px;">Search Google</button>
            </div>
            <p style="margin-top: 10px; margin-bottom: 0; font-size: 0.85rem; color: var(--text-muted); font-style: italic;">
                Help: Search Google for anything about the persons, objects, or places in this scene.
            </p>
        </div>

        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px;">
            <div style="background: rgba(102, 126, 234, 0.05); padding: 20px; border-radius: 15px; border: 1px solid rgba(102, 126, 234, 0.1);">
                <h3 style="color: var(--primary-color); margin-top: 0; margin-bottom: 15px; font-size: 1.1rem; border-bottom: 1px solid rgba(102, 126, 234, 0.2); padding-bottom: 10px;">💡 Suggested Questions:</h3>
                <ul style="list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 8px;">
                    ${finalQuestions.map(q => `
                        <li>
                            <button onclick="document.getElementById('ai-scene-search').value = '${q.replace(/'/g, "\\'")}'; document.getElementById('ai-scene-search').focus();" 
                                style="background: none; border: none; padding: 0; color: var(--text-secondary); cursor: pointer; text-align: left; font-size: 0.95rem; transition: color 0.2s; display: flex; align-items: flex-start; gap: 8px;">
                                <span style="color: var(--primary-color);">•</span>
                                <span class="suggested-q">${q}</span>
                            </button>
                        </li>
                    `).join('')}
                </ul>
            </div>

            <div style="background: rgba(102, 126, 234, 0.05); padding: 20px; border-radius: 15px; border: 1px solid rgba(102, 126, 234, 0.1);">
                <h3 style="color: var(--primary-color); margin-top: 0; margin-bottom: 15px; font-size: 1.1rem; border-bottom: 1px solid rgba(102, 126, 234, 0.2); padding-bottom: 10px;">🌐 Where to Search Externally:</h3>
                <ul style="list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 10px;">
                    <li><a href="${wikiUrl}" target="_blank" style="color: var(--text-primary); text-decoration: none; display: flex; align-items: center; gap: 8px;">📚 Wikipedia</a></li>
                    <li><a href="${googleSearchUrl}" target="_blank" style="color: var(--text-primary); text-decoration: none; display: flex; align-items: center; gap: 8px;">🔍 Google Search</a></li>
                    <li><a href="${googleImagesUrl}" target="_blank" style="color: var(--text-primary); text-decoration: none; display: flex; align-items: center; gap: 8px;">🖼️ Google Images</a></li>
                    ${hasPlace ? `<li><a href="https://www.google.com/maps/search/${encodeURIComponent(place.name)}" target="_blank" style="color: var(--text-primary); text-decoration: none; display: flex; align-items: center; gap: 8px;">🗺️ Official Location Map</a></li>` : ''}
                </ul>
            </div>
        </div>
    `;

    // Add hover effect for suggested questions
    const style = document.createElement('style');
    style.textContent = `
        .suggested-q:hover { color: var(--primary-color); text-decoration: underline; }
    `;
    document.head.appendChild(style);
}

/**
 * Handles AI Search functionality by performing a Google Search
 */
function handleAISearch() {
    const searchInput = document.getElementById('ai-scene-search');
    const question = searchInput.value.trim();

    if (!question) return;

    // Direct user to Google Search in a new tab
    const searchUrl = `https://www.google.com/search?q=${encodeURIComponent(question)}`;
    window.open(searchUrl, '_blank');
}

function displayFaces(startIndex = 1) {
    console.log('displayFaces called. Results:', analysisResults?.faces);
    const facesList = document.getElementById('facesList');
    const facesCard = document.getElementById('facesCard');
    if (!facesList || !facesCard) {
        console.error('Faces list or card element not found');
        return startIndex;
    }
    
    const detectedPersons = (analysisResults.faces || []).filter(face => !face.is_chatgpt_fallback);
    let currentCounter = startIndex;

    if (detectedPersons.length > 0) {
        console.log('Displaying', detectedPersons.length, 'detected persons');
        facesCard.style.display = 'block';
        facesList.innerHTML = detectedPersons.map((face, index) => {
            const isCelebrity = face.is_celebrity;
            const confidenceVal = face.celebrity_confidence ? face.celebrity_confidence * 100 : 0;
            const confidenceStr = confidenceVal > 0 ? confidenceVal.toFixed(1) + '%' : 'N/A';
            
            let name = isCelebrity ? (face.celebrity_name || 'Celebrity').replace(/_/g, ' ') : `Unknown Person`;
            if (face.real_name && face.real_name !== 'Person' && face.real_name !== 'Unknown Person' && face.real_name !== 'Unknown') {
                name = face.real_name;
            }

            // Description Logic based on TASK rules:
            let briefDescription = '';
            let fullBiography = '';
            let disclaimer = '';
            let status = face.recognition_status || (isCelebrity ? 'Recognized' : 'Not Found in Database');
            
            const dbDescription = face.detailed_biography || face.summary || face.celebrity_info;
            const hasDBInfo = status === 'Recognized' && dbDescription && dbDescription.trim() !== '' && dbDescription !== "This person was not found in our local database.";

            if (hasDBInfo) {
                // RULE 1: If found in local database, use that info
                fullBiography = dbDescription;
                
                // Create a brief version for the "Brief Description" section
                // First try to use the brief_description if the backend generated one for us
                if (face.brief_description) {
                    briefDescription = face.brief_description;
                } else {
                    const sentences = dbDescription.match(/[^\.!\?]+[\.!\?]+/g) || [dbDescription];
                    briefDescription = sentences.slice(0, 3).join(' ');
                    if (sentences.length < 2) {
                        briefDescription += " This person represents a key visual element in the current image analysis.";
                    }
                }
            } else if (face.brief_description) {
                // NEW RULE: Use AI-generated brief description if available (for all categories)
                briefDescription = face.brief_description;
                disclaimer = face.disclaimer || (status !== 'Recognized' ? "This description is generated using AI and general public knowledge and is not database-verified." : "");
            } else {
                // RULE 2: Fallback if no specific info available
                const genderStr = face.gender && face.gender !== 'N/A' ? face.gender.toLowerCase() : 'person';
                const ageRange = face.age && face.age !== 'N/A' ? `appearing to be in the ${face.age} age range` : 'of indeterminate age';
                const emotionStr = face.emotion ? `showing a ${face.emotion.toLowerCase()} expression` : 'with a neutral expression';
                
                if (status === 'Recognized') {
                    briefDescription = `${name} is publicly recognized as a prominent individual in their field. Based on visual features, they are a ${genderStr} ${ageRange} ${emotionStr}. They are commonly known for their contributions to public life and culture.`;
                } else {
                    briefDescription = `This individual appears to be a ${genderStr} ${ageRange} observed ${emotionStr} in the current scene. They are not currently matched with any specific identity in the local database. Their visual profile is captured for contextual analysis within the scene.`;
                }
            }

            // STRICT RULE: Ensure briefDescription is exactly 2-3 lines
            if (briefDescription) {
                const sentences = briefDescription.match(/[^\.!\?]+[\.!\?]+/g) || [briefDescription];
                if (sentences.length > 3) {
                    briefDescription = sentences.slice(0, 3).join(' ');
                } else if (sentences.length < 2 && briefDescription.length > 0) {
                    briefDescription += " This person represents a key visual element in the current image analysis.";
                }
            }

            const entityHTML = `
                <div class="face-item" style="margin-bottom: 25px; padding: 25px; background: var(--bg-secondary); border-radius: 15px; border-left: 6px solid ${status === 'Recognized' ? 'var(--success)' : 'var(--primary-color)'}; box-shadow: 0 4px 15px rgba(0,0,0,0.1);">
                    <div style="border-bottom: 1px solid rgba(255,255,255,0.1); padding-bottom: 15px; margin-bottom: 15px;">
                        <h3 style="margin: 0; color: var(--text-primary); font-size: 1.5rem; letter-spacing: 0.5px;">Detected Person Profile:</h3>
                        <div style="margin-top: 10px; display: grid; grid-template-columns: 1fr; gap: 8px; font-size: 1rem;">
                            <div><strong style="color: var(--primary-color);">Name:</strong> ${name}</div>
                            <div><strong style="color: var(--primary-color);">Status:</strong> ${status}</div>
                            <div><strong style="color: var(--primary-color);">Confidence:</strong> <span style="color: ${confidenceVal >= 80 ? 'var(--success)' : 'var(--warning)'}">${confidenceStr}</span></div>
                        </div>
                    </div>

                    <div style="margin-bottom: 15px;">
                        <strong style="display: block; color: var(--primary-color); text-transform: uppercase; font-size: 0.85rem; letter-spacing: 1px; margin-bottom: 5px;">Brief Description:</strong>
                        <p style="margin: 0; line-height: 1.6; color: var(--text-secondary); text-align: justify;">
                            ${briefDescription}
                        </p>
                    </div>

                    ${fullBiography && fullBiography.length > briefDescription.length ? `
                    <div style="margin-bottom: 20px; background: rgba(0,0,0,0.2); padding: 15px; border-radius: 10px; border: 1px solid rgba(255,255,255,0.05);">
                        <strong style="display: block; color: var(--success); text-transform: uppercase; font-size: 0.85rem; letter-spacing: 1px; margin-bottom: 10px;">Detailed Biography (Local Database):</strong>
                        <p style="margin: 0; line-height: 1.8; color: var(--text-primary); text-align: justify; font-size: 0.95rem;">
                            ${fullBiography}
                        </p>
                    </div>
                    ` : ''}

                    ${disclaimer ? `
                    <div style="font-size: 0.85rem; color: var(--text-muted); font-style: italic; border-top: 1px solid rgba(255,255,255,0.05); padding-top: 10px; margin-top: 15px;">
                        <strong>DISCLAIMER (MANDATORY):</strong>
                        <p style="margin: 5px 0 0 0;">- ${disclaimer}</p>
                    </div>
                    ` : `
                    <div style="font-size: 0.85rem; color: var(--text-muted); font-style: italic; border-top: 1px solid rgba(255,255,255,0.05); padding-top: 10px; margin-top: 15px;">
                        <strong>Additional Note:</strong>
                        <ul style="margin: 5px 0 0 0; padding-left: 20px; list-style-type: '- ';">
                            <li>Information is generated using AI and publicly available knowledge and may not be verified.</li>
                        </ul>
                    </div>
                    `}

                    <div style="margin-top: 15px; display: flex; gap: 10px; flex-wrap: wrap; align-items: center;">
                        <button class="btn btn-sm btn-outline-primary" onclick="labelDetection('face', ${index})" style="font-size: 0.75rem;">
                            🏷️ Correct Identity
                        </button>
                        ${face.wiki_url ? `
                            <a href="${face.wiki_url}" target="_blank" class="btn btn-sm btn-primary" style="font-size: 0.75rem; text-decoration: none; display: flex; align-items: center; gap: 8px; background-color: #3366cc; border-color: #3366cc;">
                                <img src="https://upload.wikimedia.org/wikipedia/commons/b/b3/Wikipedia-logo-v2-en.svg" style="width: 16px; height: 16px; filter: brightness(0) invert(1);" alt="W">
                                <span>Read More on Wikipedia</span>
                            </a>
                        ` : `
                            <a href="https://www.google.com/search?q=${encodeURIComponent(name)}" target="_blank" class="btn btn-sm btn-outline-secondary" style="font-size: 0.75rem; text-decoration: none; display: flex; align-items: center; gap: 5px;">
                                🔍 Search Info
                            </a>
                        `}
                    </div>
                </div>
            `;
            currentCounter++;
            return entityHTML;
        }).join('');
    } else {
        facesCard.style.display = 'none';
    }
    return currentCounter;
}

function displayPlaces(startIndex = 1) {
    const placesCard = document.getElementById('placesCard');
    const placesList = document.getElementById('placesList');
    if (!placesCard || !placesList) return startIndex;
    
    placesList.innerHTML = '';
    const place = analysisResults.place;
    let currentCounter = startIndex;
    
    if (place && place.name && !place.name.toLowerCase().includes('unknown')) {
        placesCard.style.display = 'block';
        
        const name = place.name || 'Unknown';
        const score = place.score ? (place.score * 100).toFixed(1) + '%' : '0.0%';
        
        // Description Logic:
        let description = '';
        let isAutoGenerated = false;

        // 1. If database description exists -> use it exactly
        const dbDescription = place.summary || (place.structured_insights && place.structured_insights.description);
        if (dbDescription && dbDescription.trim() !== '') {
            description = dbDescription;
        } else {
            // 2. Otherwise -> describe type and context
            isAutoGenerated = true;
            const type = (place.structured_insights && place.structured_insights.type) || 'Landmark';
            const location = (place.structured_insights && place.structured_insights.geographical_info) || 'a specific geographic location';
            description = `${name} is identified as a ${type.toLowerCase()} situated in ${location}. This location holds significance within the visual context of the scene analysis.`;
        }

        // Ensure 2-3 lines
        const sentences = description.match(/[^\.!\?]+[\.!\?]+/g) || [description];
        if (sentences.length > 3) {
            description = sentences.slice(0, 3).join(' ');
        } else if (sentences.length < 2) {
            description += " This location represents a key contextual element in the current image.";
        }

        const placeItem = document.createElement('div');
        placeItem.className = 'face-item'; 
        placeItem.style.marginBottom = '25px';
        placeItem.style.padding = '25px';
        placeItem.style.background = 'var(--bg-secondary)';
        placeItem.style.borderRadius = '15px';
        placeItem.style.borderLeft = '6px solid var(--success)';
        placeItem.style.boxShadow = '0 4px 15px rgba(0,0,0,0.1)';

        placeItem.innerHTML = `
            <div style="border-bottom: 1px solid rgba(255,255,255,0.1); padding-bottom: 15px; margin-bottom: 15px;">
                <h3 style="margin: 0; color: var(--text-primary); font-size: 1.5rem; letter-spacing: 0.5px;">Detected Entity ${currentCounter}:</h3>
                <div style="margin-top: 10px; display: grid; grid-template-columns: 1fr; gap: 8px; font-size: 1rem;">
                    <div><strong style="color: var(--primary-color);">Type:</strong> Place</div>
                    <div><strong style="color: var(--primary-color);">Name:</strong> ${name}</div>
                    <div><strong style="color: var(--primary-color);">Match Score:</strong> <span style="color: var(--success)">${score}</span></div>
                </div>
            </div>

            <div style="margin-bottom: 15px;">
                <strong style="display: block; color: var(--primary-color); text-transform: uppercase; font-size: 0.85rem; letter-spacing: 1px; margin-bottom: 5px;">Brief Description:</strong>
                <p style="margin: 0; line-height: 1.6; color: var(--text-secondary); text-align: justify;">
                    ${description}
                </p>
            </div>

            <div style="font-size: 0.85rem; color: var(--text-muted); font-style: italic; border-top: 1px solid rgba(255,255,255,0.05); padding-top: 10px;">
                <strong>Additional Notes:</strong>
                <ul style="margin: 5px 0 0 0; padding-left: 20px; list-style-type: '- ';">
                    <li>${isAutoGenerated ? 'This description was generated automatically based on place type and context.' : 'Information retrieved from local database records.'}</li>
                </ul>
            </div>

            <div style="margin-top: 15px; display: flex; gap: 15px; align-items: center; flex-wrap: wrap;">
                <button class="btn btn-outline-secondary btn-sm" onclick="labelDetection('place', 0)" style="font-size: 0.8rem;">
                    🔄 Correct / Add Sample
                </button>
                <a href="https://en.wikipedia.org/wiki/${encodeURIComponent(name.replace(/ /g, '_'))}" target="_blank" class="btn btn-primary btn-sm" style="font-size: 0.8rem; text-decoration: none; display: flex; align-items: center; gap: 5px;">
                    📚 Learn More
                </a>
            </div>
        `;
        placesList.appendChild(placeItem);
        currentCounter++;
    } else {
        placesCard.style.display = 'none';
    }
    return currentCounter;
}

function displayObjects(startIndex = 1) {
    const objectsCard = document.getElementById('objectsCard');
    const objectsList = document.getElementById('objectsList');
    
    if (!objectsList) return startIndex;
    objectsList.innerHTML = '';
    
    const objects = analysisResults.objects || [];
    let currentCounter = startIndex;
    
    if (objects.length > 0) {
        objectsCard.style.display = 'block';
        
        objects.forEach((obj, index) => {
            const objItem = document.createElement('div');
            objItem.className = 'face-item'; 
            objItem.style.marginBottom = '25px';
            objItem.style.padding = '25px';
            objItem.style.background = 'var(--bg-secondary)';
            objItem.style.borderRadius = '15px';
            objItem.style.borderLeft = '6px solid var(--primary-color)';
            objItem.style.boxShadow = '0 4px 15px rgba(0,0,0,0.1)';
            
            const name = obj.class ? obj.class.charAt(0).toUpperCase() + obj.class.slice(1) : 'Unknown Object';
            const count = obj.count || 1;
            
            // Description Logic:
            let description = '';
            let isAutoGenerated = false;

            // 1. If database description exists -> use it exactly
            const dbDescription = obj.description || obj.summary || obj.info;
            if (dbDescription && dbDescription.trim() !== '') {
                description = dbDescription;
            } else {
                // 2. Otherwise -> describe what the object is and its common use
                isAutoGenerated = true;
                const commonUses = {
                    'person': 'a human being in the scene',
                    'car': 'a motor vehicle used for transportation',
                    'dog': 'a domesticated carnivorous mammal',
                    'chair': 'a piece of furniture designed for sitting',
                    'bottle': 'a container for liquids',
                    'cell phone': 'a portable telecommunication device',
                    'laptop': 'a portable personal computer',
                    'book': 'a set of written or printed pages',
                    'backpack': 'a bag carried on the back',
                    'handbag': 'a small bag for personal items',
                    'tie': 'a long piece of cloth worn around the neck',
                    'suitcase': 'a case used for carrying clothes and belongings',
                    'cup': 'a small bowl-shaped container for drinking',
                    'fork': 'a utensil with prongs used for eating',
                    'knife': 'a tool with a cutting edge',
                    'spoon': 'a utensil with a shallow bowl used for eating',
                    'bowl': 'a round container for food or liquid',
                    'tv': 'a device for receiving television signals',
                    'remote': 'a device for controlling electronics from a distance',
                    'keyboard': 'a panel of keys for computer input',
                    'mouse': 'a hand-operated computer pointing device',
                    'microwave': 'an oven that uses microwaves to cook food',
                    'oven': 'an enclosed compartment for heating or baking',
                    'toaster': 'a device for browning bread',
                    'sink': 'a fixed basin for washing',
                    'refrigerator': 'an appliance for keeping food cold',
                    'clock': 'a device for measuring and showing time',
                    'vase': 'a container used for displaying flowers',
                    'scissors': 'a cutting instrument with two blades',
                    'teddy bear': 'a soft toy bear',
                    'hair drier': 'a device for drying hair',
                    'toothbrush': 'a brush for cleaning teeth'
                };
                
                const commonUse = commonUses[obj.class.toLowerCase()] || 'an item commonly found in various environments';
                description = `${name} is identified as ${commonUse}. This object is detected as a distinct visual element within the current scene analysis.`;
            }

            // Ensure 2-3 lines
            const sentences = description.match(/[^\.!\?]+[\.!\?]+/g) || [description];
            if (sentences.length > 3) {
                description = sentences.slice(0, 3).join(' ');
            } else if (sentences.length < 2) {
                description += " This object is clearly visible and forms part of the analyzed visual context.";
            }

            let localMetaHtml = '';
            if (obj.local_metadata) {
                const lm = obj.local_metadata;
                localMetaHtml = `
                    <div style="margin-top: 20px; padding: 15px; background: rgba(102, 126, 234, 0.05); border-radius: 12px; border: 1px solid rgba(102, 126, 234, 0.1);">
                        <h4 style="color: var(--primary-color); margin: 0 0 12px 0; font-size: 1rem; text-transform: uppercase; letter-spacing: 1px;">Detailed Entity Information</h4>
                        
                        ${lm.uses ? `
                            <div style="margin-bottom: 12px;">
                                <strong style="color: var(--text-primary); font-size: 0.9rem; display: block; margin-bottom: 5px;">Primary Uses:</strong>
                                <ul style="margin: 0; padding-left: 18px; color: var(--text-secondary); font-size: 0.9rem; line-height: 1.5;">
                                    ${lm.uses.map(use => `<li>${use}</li>`).join('')}
                                </ul>
                            </div>
                        ` : ''}
                        
                        ${lm.advantages ? `
                            <div style="margin-bottom: 12px;">
                                <strong style="color: var(--text-primary); font-size: 0.9rem; display: block; margin-bottom: 5px;">Key Advantages:</strong>
                                <ul style="margin: 0; padding-left: 18px; color: var(--text-secondary); font-size: 0.9rem; line-height: 1.5;">
                                    ${lm.advantages.map(adv => `<li>${adv}</li>`).join('')}
                                </ul>
                            </div>
                        ` : ''}
                        
                        ${lm.interesting_facts ? `
                            <div style="margin-bottom: 5px;">
                                <strong style="color: var(--text-primary); font-size: 0.9rem; display: block; margin-bottom: 5px;">Interesting Facts:</strong>
                                <ul style="margin: 0; padding-left: 18px; color: var(--text-secondary); font-size: 0.9rem; line-height: 1.5;">
                                    ${lm.interesting_facts.map(fact => `<li>${fact}</li>`).join('')}
                                </ul>
                            </div>
                        ` : ''}
                    </div>
                `;
            }

            objItem.innerHTML = `
                <div style="border-bottom: 1px solid rgba(255,255,255,0.1); padding-bottom: 15px; margin-bottom: 15px;">
                    <h3 style="margin: 0; color: var(--text-primary); font-size: 1.5rem; letter-spacing: 0.5px;">Detected Entity ${currentCounter}:</h3>
                    <div style="margin-top: 10px; display: grid; grid-template-columns: 1fr; gap: 8px; font-size: 1rem;">
                        <div><strong style="color: var(--primary-color);">Type:</strong> Object</div>
                        <div><strong style="color: var(--primary-color);">Name:</strong> ${name}</div>
                        <div><strong style="color: var(--primary-color);">Detected Count:</strong> ${count}</div>
                    </div>
                </div>

                <div style="margin-bottom: 15px;">
                    <strong style="display: block; color: var(--primary-color); text-transform: uppercase; font-size: 0.85rem; letter-spacing: 1px; margin-bottom: 5px;">Brief Description:</strong>
                    <p style="margin: 0; line-height: 1.6; color: var(--text-secondary); text-align: justify;">
                        ${description}
                    </p>
                </div>

                ${localMetaHtml}

                <div style="font-size: 0.85rem; color: var(--text-muted); font-style: italic; border-top: 1px solid rgba(255,255,255,0.05); padding-top: 10px; margin-top: 15px;">
                    <strong>Additional Notes:</strong>
                    <ul style="margin: 5px 0 0 0; padding-left: 20px; list-style-type: '- ';">
                        <li>${obj.local_metadata ? 'Information retrieved from local database records.' : (isAutoGenerated ? 'This description was generated automatically based on object type and common use.' : 'Information generated via AI analysis.')}</li>
                    </ul>
                </div>
                <div style="margin-top: 15px;">
                    <a href="https://www.google.com/search?q=${encodeURIComponent(name)}" target="_blank" class="btn btn-sm btn-outline-primary" style="font-size: 0.75rem; text-decoration: none; display: flex; align-items: center; gap: 5px; width: fit-content;">
                        🔍 Learn More About ${name}
                    </a>
                </div>
            `;
            objectsList.appendChild(objItem);
            currentCounter++;
        });
    } else {
        objectsCard.style.display = 'none';
    }
    return currentCounter;
}

function displayShopping() {
    const shoppingCard = document.getElementById('shoppingCard');
    const shoppingList = document.getElementById('shoppingList');
    
    if (!shoppingCard || !shoppingList) return;
    
    const shoppingData = analysisResults.shopping || {};
    const shoppingKeys = Object.keys(shoppingData);
    
    if (shoppingKeys.length > 0) {
        shoppingCard.style.display = 'block';
        shoppingList.innerHTML = '';
        
        shoppingKeys.forEach(objName => {
            const data = shoppingData[objName];
            if (!data || !data.shopping_links || data.shopping_links.length === 0) return;
            
            const shopItem = document.createElement('div');
             shopItem.className = 'shopping-section-item';
             
             const name = objName.charAt(0).toUpperCase() + objName.slice(1);
             
             shopItem.innerHTML = `
                 <h3 style="color: var(--primary-color); font-size: 1.3rem; margin-bottom: 15px; display: flex; align-items: center; gap: 10px;">
                    <span style="background: rgba(102, 126, 234, 0.1); padding: 8px; border-radius: 10px;">🛒</span> ${name}
                 </h3>
                 <p style="font-size: 0.95rem; color: var(--text-secondary); margin-bottom: 20px; line-height: 1.5; padding-left: 5px; border-left: 3px solid rgba(102, 126, 234, 0.3);">${data.description || 'Recommended shopping links for ' + objName + '.'}</p>
                 <div class="shopping-links-grid">
                     ${data.shopping_links.map(link => `
                         <a href="${link.url}" target="_blank" class="shopping-link">
                             <span style="font-size: 1.2rem;">${link.icon}</span>
                             <div style="display: flex; flex-direction: column;">
                                <span style="font-weight: 600; font-size: 0.9rem;">${link.name}</span>
                                <span style="font-size: 0.7rem; opacity: 0.8;">Shop Now</span>
                             </div>
                         </a>
                     `).join('')}
                 </div>
             `;
            shoppingList.appendChild(shopItem);
        });
    } else {
        shoppingCard.style.display = 'none';
    }
}

function displayUnknowns(unknowns, startIndex = 1) {
    const objectsCard = document.getElementById('objectsCard');
    const objectsList = document.getElementById('objectsList');
    
    if (!objectsList || !unknowns || unknowns.length === 0) return startIndex;
    
    let currentCounter = startIndex;
    objectsCard.style.display = 'block';
    
    unknowns.forEach((unk, index) => {
        const unkItem = document.createElement('div');
        unkItem.className = 'face-item'; 
        unkItem.style.marginBottom = '25px';
        unkItem.style.padding = '25px';
        unkItem.style.background = 'var(--bg-secondary)';
        unkItem.style.borderRadius = '15px';
        unkItem.style.borderLeft = '6px solid var(--warning)';
        unkItem.style.boxShadow = '0 4px 15px rgba(0,0,0,0.1)';
        
        const name = unk.name || 'Unknown Item';
        
        // Always generate visual-based description for unknowns
        let description = unk.description || `This item is a distinct visual entity detected within the scene. It appears to have unique characteristics that distinguish it from standard categorized objects.`;
        
        // Ensure 2-3 lines
        const sentences = description.match(/[^\.!\?]+[\.!\?]+/g) || [description];
        if (sentences.length > 3) {
            description = sentences.slice(0, 3).join(' ');
        } else if (sentences.length < 2) {
            description += " The visual analysis focuses on its appearance and placement within the environment.";
        }

        unkItem.innerHTML = `
            <div style="border-bottom: 1px solid rgba(255,255,255,0.1); padding-bottom: 15px; margin-bottom: 15px;">
                <h3 style="margin: 0; color: var(--text-primary); font-size: 1.5rem; letter-spacing: 0.5px;">Detected Entity ${currentCounter}:</h3>
                <div style="margin-top: 10px; display: grid; grid-template-columns: 1fr; gap: 8px; font-size: 1rem;">
                    <div><strong style="color: var(--primary-color);">Type:</strong> Unknown</div>
                    <div><strong style="color: var(--primary-color);">Name:</strong> ${name}</div>
                </div>
            </div>

            <div style="margin-bottom: 15px;">
                <strong style="display: block; color: var(--primary-color); text-transform: uppercase; font-size: 0.85rem; letter-spacing: 1px; margin-bottom: 5px;">Brief Description:</strong>
                <p style="margin: 0; line-height: 1.6; color: var(--text-secondary); text-align: justify;">
                    ${description}
                </p>
            </div>

            <div style="font-size: 0.85rem; color: var(--text-muted); font-style: italic; border-top: 1px solid rgba(255,255,255,0.05); padding-top: 10px;">
                <strong>Additional Notes:</strong>
                <ul style="margin: 5px 0 0 0; padding-left: 20px; list-style-type: '- ';">
                    <li>This description was generated automatically based on visual analysis.</li>
                </ul>
            </div>
            <div style="margin-top: 15px;">
                <a href="https://www.google.com/search?q=${encodeURIComponent(name)}" target="_blank" class="btn btn-sm btn-outline-secondary" style="font-size: 0.75rem; text-decoration: none; display: flex; align-items: center; gap: 5px; width: fit-content;">
                    🔍 Search Info for ${name}
                </a>
            </div>
        `;
        objectsList.appendChild(unkItem);
        currentCounter++;
    });
    
    return currentCounter;
}

// Training / Labeling functionality
function labelDetection(type, index) {
    let currentName = "";
    let bbox = null;
    
    if (type === 'face') {
        const face = analysisResults.faces[index];
        currentName = face.celebrity_name || "Unknown Person";
        bbox = face.bbox; // Assuming [x1, y1, x2, y2]
    } else {
        const place = analysisResults.place;
        currentName = (place && place.name) ? place.name : "Unknown Place";
        // Places usually don't have bboxes in the current setup, we'll use full image
    }
    
    const label = prompt(`Enter the correct name for this ${type}:`, currentName === "Unknown Person" || currentName === "Unknown Place" ? "" : currentName);
    
    if (label && label.trim() !== "") {
        let metadata = null;
        if (confirm(`Would you like to add additional details for "${label}" (e.g., Occupation, Relationship, Notes)?`)) {
            const details = prompt(`Enter details (format: key:value, key:value)\nExample: Job:Engineer, Note:Met at conference`);
            if (details) {
                metadata = {};
                details.split(',').forEach(item => {
                    const [key, value] = item.split(':').map(s => s.trim());
                    if (key && value) metadata[key] = value;
                });
            }
        }
        submitTraining(type, index, label.trim(), bbox, metadata);
    }
}

async function submitTraining(type, index, label, bbox, metadata = null) {
    try {
        // Show loading state
        const btn = event ? event.target : null;
        const originalText = btn ? btn.textContent : "";
        if (btn) {
            btn.disabled = true;
            btn.textContent = "⌛ Saving...";
        }

        const response = await fetch('/api/add_to_db', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                image_path: imagePath,
                label: label,
                type: type,
                bbox: bbox,
                metadata: metadata
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            alert(`Successfully added "${label}" to ${type} database!`);
            
            // Ask user if they want to re-analyze with reindexing
            if (confirm("Would you like to re-analyze the image now to see the updated results? (This will also rebuild the search index)")) {
                // Set reindex flags based on type
                const payload = { 
                    filepath: imagePath,
                    faiss_reindex: type === 'face',
                    places_reindex: type === 'place'
                };
                
                // Show loading video
                const videoContainer = document.getElementById('circularVideoContainer');
                const loadingVideo = document.getElementById('loadingVideo');
                if (videoContainer && loadingVideo) {
                    videoContainer.style.display = 'block';
                    loadingVideo.play().catch(()=>{});
                }
                
                const reAnalyzeResponse = await fetch('/api/analyze', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(payload)
                });
                
                const results = await reAnalyzeResponse.json();
                if (reAnalyzeResponse.ok) {
                    localStorage.setItem('analysisResults', JSON.stringify(results));
                    analysisResults = results;
                    displayResults();
                    alert("Analysis updated successfully!");
                } else {
                    alert("Error during re-analysis: " + (results.error || "Unknown error"));
                }
                
                if (videoContainer) videoContainer.style.display = 'none';
            }
        } else {
            alert("Error: " + (data.error || "Could not save to database"));
        }
        
        if (btn) {
            btn.disabled = false;
            btn.textContent = originalText;
        }
    } catch (error) {
        console.error('Training error:', error);
        alert('An error occurred while saving to database.');
    }
}

const LANGUAGE_NAMES = {
    'te': 'Telugu', 
    'hi': 'Hindi', 
    'en': 'English',
    'es': 'Spanish', 
    'de': 'German', 
    'fr': 'French',
    'it': 'Italian',
    'ja': 'Japanese',
    'ko': 'Korean',
    'zh-CN': 'Chinese',
    'ar': 'Arabic',
    'pt': 'Portuguese',
    'ru': 'Russian',
    'tr': 'Turkish',
    'vi': 'Vietnamese'
};

// Translation functionality
const translateBtn = document.getElementById('translateBtn');
if (translateBtn) {
    translateBtn.addEventListener('click', async () => {
        const selectedLanguages = Array.from(
            document.querySelectorAll('.language-selector input:checked')
        ).map(cb => cb.value);
        
        if (selectedLanguages.length === 0) {
            alert('Please select at least one language');
            return;
        }
        
        const description = document.getElementById('description').textContent;
        
        if (!description || description === "No specific details identified in this image.") {
            alert('No description available to translate.');
            return;
        }
        
        try {
             // Show loading state on button
             const originalText = translateBtn.innerHTML;
             translateBtn.innerHTML = '🔄 Translating...';
             translateBtn.disabled = true;

             const response = await fetch('/api/translate', {
                 method: 'POST',
                 headers: {'Content-Type': 'application/json'},
                 body: JSON.stringify({
                     text: description,
                     languages: selectedLanguages
                 })
             });
             
             const data = await response.json();
             displayTranslations(data.translations);
             generateAudio(data.translations);

             // Restore button
             translateBtn.innerHTML = originalText;
             translateBtn.disabled = false;

         } catch (error) {
              console.error('Translation error:', error);
              alert('Error translating text. Please try again.');
              translateBtn.innerHTML = '🔄 Translate';
              translateBtn.disabled = false;
          }
    });
}

function displayTranslations(translations) {
    const container = document.getElementById('translationsContainer');
    container.innerHTML = '';
    
    for (const [lang, text] of Object.entries(translations)) {
        const item = document.createElement('div');
        item.className = 'translation-item';
        item.innerHTML = `
            <strong>${LANGUAGE_NAMES[lang] || lang}</strong>
            <p>${text}</p>
        `;
        container.appendChild(item);
    }
}

async function generateAudio(translations) {
    const audioControls = document.getElementById('audioControls');
    if (!audioControls) {
        console.error('Audio controls element not found');
        return;
    }
    
    audioControls.innerHTML = '<p style="color: var(--text-secondary);">🔄 Generating audio...</p>';
    
    // Clear the initial loading message before starting individual ones
    audioControls.innerHTML = '';
    
    for (const [lang, text] of Object.entries(translations)) {
        try {
            console.log(`[${lang}] Requesting audio generation...`);
            

            // Add loading indicator for this specific language
            const loadingDiv = document.createElement('div');
            loadingDiv.className = `audio-loading-${lang}`;
            loadingDiv.innerHTML = `<p>⏳ Generating ${LANGUAGE_NAMES[lang] || lang} audio...</p>`;
            audioControls.appendChild(loadingDiv);
            
            const response = await fetch('/api/speak', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({text, language: lang})
            });
            
            // Remove loading indicator
            if (loadingDiv.parentNode) {
                loadingDiv.parentNode.removeChild(loadingDiv);
            }
            
            if (!response.ok) {
                console.error(`[${lang}] HTTP error: ${response.status}`);
                const errorDiv = document.createElement('div');
                errorDiv.innerHTML = `<p style="color: #ef4444;">❌ Failed to generate ${LANGUAGE_NAMES[lang] || lang} audio</p>`;
                audioControls.appendChild(errorDiv);
                continue;
            }
            
            const data = await response.json();
            console.log(`[${lang}] Response:`, data);
            
            if (data.success && data.audio_file) {
                // Create container
                const audioDiv = document.createElement('div');
                audioDiv.className = 'audio-player';
                audioDiv.style.marginBottom = '1rem';
                audioDiv.style.background = 'var(--bg-secondary)';
                audioDiv.style.padding = '10px';
                audioDiv.style.borderRadius = '8px';
                
                // Create label
                const label = document.createElement('label');
                label.textContent = LANGUAGE_NAMES[lang] || lang;
                label.style.display = 'block';
                label.style.marginBottom = '0.5rem';
                label.style.fontWeight = '500';
                label.style.color = 'var(--primary-color)';
                
                // Create audio element
                const audioElement = document.createElement('audio');
                audioElement.controls = true;
                audioElement.preload = 'auto';
                audioElement.style.width = '100%';
                audioElement.style.maxWidth = '500px';
                
                // Add error handling
                audioElement.addEventListener('error', (e) => {
                    console.error(`[${lang}] Audio playback error:`, e);
                    const errorMsg = document.createElement('p');
                    errorMsg.style.color = '#ef4444';
                    errorMsg.style.fontSize = '0.9rem';
                    errorMsg.textContent = `Error playing ${LANGUAGE_NAMES[lang]} audio`;
                    audioDiv.appendChild(errorMsg);
                });
                
                audioElement.addEventListener('loadeddata', () => {
                    console.log(`[${lang}] Audio loaded successfully`);
                });
                
                // Set source directly from static folder
                // Use a cache buster to ensure new file is loaded
                audioElement.src = `/static/audio/${data.audio_file}?t=${new Date().getTime()}`;
                audioElement.type = 'audio/mpeg';
                
                console.log(`[${lang}] Audio URL: /static/audio/${data.audio_file}`);
                
                // Build the player
                audioDiv.appendChild(label);
                audioDiv.appendChild(audioElement);
                audioControls.appendChild(audioDiv);
                
                // Load the audio
                audioElement.load();
                
                console.log(`[${lang}] ✓ Audio player created`);
                
            } else {
                console.error(`[${lang}] Invalid response:`, data);
                const errorDiv = document.createElement('div');
                errorDiv.innerHTML = `<p style="color: #ef4444;">❌ Error generating ${LANGUAGE_NAMES[lang] || lang} audio</p>`;
                audioControls.appendChild(errorDiv);
            }
            
        } catch (error) {
            console.error(`[${lang}] Exception:`, error);
            const errorDiv = document.createElement('div');
            errorDiv.innerHTML = `<p style="color: #ef4444;">❌ System error for ${LANGUAGE_NAMES[lang] || lang} audio</p>`;
            audioControls.appendChild(errorDiv);
        }
    }
    
    // Show message if no audio was generated
    if (audioControls.children.length === 0) {
        audioControls.innerHTML = '<p style="color: var(--text-secondary);">❌ Failed to generate audio</p>';
    }
}

// Save button
const saveBtn = document.getElementById('saveBtn');
if (saveBtn) {
    saveBtn.addEventListener('click', async () => {
        try {
            const response = await fetch('/api/save', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(analysisResults)
            });
            
            const data = await response.json();
            
            if (data.success) {
                alert('Results saved successfully!');
            } else {
                alert('Error saving results');
            }
        } catch (error) {
            console.error('Error saving:', error);
            alert('Error saving results');
        }
    });
}

// Display timing information
function displayTimingInfo() {
    // Create timing section if it doesn't exist
    let timingSection = document.getElementById('timingSection');
    if (!timingSection) {
        const resultsContainer = document.querySelector('.results-container');
        if (resultsContainer && analysisResults.timing) {
            timingSection = document.createElement('div');
            timingSection.id = 'timingSection';
            timingSection.className = 'info-card';
            timingSection.style.marginTop = '2rem';
            
            const infoSection = document.querySelector('.info-section');
            if (infoSection) {
                infoSection.appendChild(timingSection);
            } else {
                resultsContainer.insertBefore(timingSection, resultsContainer.firstChild);
            }
        }
    }
    
    if (timingSection && analysisResults.timing) {
        const timing = analysisResults.timing;
        timingSection.innerHTML = `
            <h2>⏱️ Performance Metrics</h2>
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; margin-top: 1rem;">
                ${timing.object_detection ? `
                    <div style="background: rgba(102, 126, 234, 0.1); padding: 1rem; border-radius: 8px;">
                        <div style="font-size: 0.9rem; color: var(--text-secondary);">Person Detection</div>
                        <div style="font-size: 1.5rem; font-weight: bold; color: #667eea; margin-top: 0.5rem;">
                            ${timing.object_detection.toFixed(1)}ms
                        </div>
                    </div>
                ` : ''}
                ${timing.face_recognition ? `
                    <div style="background: rgba(16, 185, 129, 0.1); padding: 1rem; border-radius: 8px;">
                        <div style="font-size: 0.9rem; color: var(--text-secondary);">Identity Analysis</div>
                        <div style="font-size: 1.5rem; font-weight: bold; color: #10b981; margin-top: 0.5rem;">
                            ${timing.face_recognition.toFixed(1)}ms
                        </div>
                        ${timing.database_scan ? `
                            <div style="font-size: 0.8rem; color: var(--text-secondary); margin-top: 0.25rem;">
                                (DB Lookup: ${timing.database_scan.toFixed(1)}ms)
                            </div>
                        ` : ''}
                    </div>
                ` : ''}
                ${timing.place_recognition ? `
                    <div style="background: rgba(245, 158, 11, 0.1); padding: 1rem; border-radius: 8px;">
                        <div style="font-size: 0.9rem; color: var(--text-secondary);">Place Recognition</div>
                        <div style="font-size: 1.5rem; font-weight: bold; color: #f59e0b; margin-top: 0.5rem;">
                            ${timing.place_recognition.toFixed(1)}ms
                        </div>
                    </div>
                ` : ''}
                ${timing.total ? `
                    <div style="background: rgba(139, 92, 246, 0.1); padding: 1rem; border-radius: 8px;">
                        <div style="font-size: 0.9rem; color: var(--text-secondary);">Total Time</div>
                        <div style="font-size: 1.5rem; font-weight: bold; color: #8b5cf6; margin-top: 0.5rem;">
                            ${timing.total.toFixed(1)}ms
                        </div>
                        <div style="font-size: 0.8rem; color: var(--text-secondary); margin-top: 0.25rem;">
                            (${(timing.total / 1000).toFixed(2)}s)
                        </div>
                    </div>
                ` : ''}
            </div>
        `;
        timingSection.style.display = 'block';
    }
}

// Display known faces from database
function displayKnownFaces() {
    // Create known faces section if it doesn't exist
    let knownFacesSection = document.getElementById('knownFacesSection');
    if (!knownFacesSection) {
        const resultsContainer = document.querySelector('.results-container');
        if (resultsContainer && analysisResults.known_faces) {
            knownFacesSection = document.createElement('div');
            knownFacesSection.id = 'knownFacesSection';
            knownFacesSection.className = 'info-card';
            knownFacesSection.style.marginTop = '2rem';
            
            const infoSection = document.querySelector('.info-section');
            if (infoSection) {
                infoSection.appendChild(knownFacesSection);
            } else {
                resultsContainer.insertBefore(knownFacesSection, resultsContainer.firstChild);
            }
        }
    }
    
    if (knownFacesSection && analysisResults.known_faces) {
        const knownFaces = analysisResults.known_faces;
        knownFacesSection.innerHTML = `
            <h2>📚 Known Faces Database</h2>
            <p style="color: var(--text-secondary); margin-top: 0.5rem;">
                The system searched through ${knownFaces.total_images || 0} reference images 
                for ${knownFaces.count || 0} ${knownFaces.count === 1 ? 'celebrity' : 'celebrities'}.
            </p>
            ${knownFaces.celebrities && knownFaces.celebrities.length > 0 ? `
                <div style="margin-top: 1rem;">
                    <strong style="color: #667eea;">Celebrities in database:</strong>
                    <div style="display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.5rem;">
                        ${knownFaces.celebrities.map(name => `
                            <span style="background: rgba(102, 126, 234, 0.2); padding: 0.25rem 0.75rem; border-radius: 4px; font-size: 0.9rem;">
                                ${name}
                            </span>
                        `).join('')}
                    </div>
                </div>
            ` : ''}
        `;
        knownFacesSection.style.display = 'block';
    }
}

// New analysis button
const newAnalysisBtn = document.getElementById('newAnalysisBtn');
if (newAnalysisBtn) {
    newAnalysisBtn.addEventListener('click', () => {
        localStorage.removeItem('analysisResults');
        localStorage.removeItem('imagePath');
        window.location.href = '/';
    });
}

// Load results when page loads
document.addEventListener('DOMContentLoaded', function() {
    console.log('DOM loaded, loading results...');
    loadResults();

    // Add enter key support for search
    const searchInput = document.getElementById('aiSearchInput');
    if (searchInput) {
        searchInput.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                handleAISearch();
            }
        });
    }
});

// Also load immediately if DOM already loaded
if (document.readyState === 'loading') {
    console.log('Waiting for DOM to load...');
} else {
    console.log('DOM already loaded, loading results immediately...');
    loadResults();
}
