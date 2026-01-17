// Assistant Chat Flow - Questions in exact order
const questions = [
  {
    id: 'layout',
    question: 'Layout: What layout would you prefer?',
    type: 'choice',
    options: ['L-shaped', 'U-shaped', 'Straight'],
    key: 'layout'
  },
  {
    id: 'style',
    question: 'Style: What style are you looking for?',
    type: 'choice',
    options: ['Modern', 'Classic', 'Minimal', 'Industrial'],
    key: 'style'
  },
  {
    id: 'cabinetColor',
    question: 'Cabinet color: What cabinet color do you prefer?',
    type: 'text',
    placeholder: 'e.g., White, Oak, Gray, Navy Blue',
    key: 'cabinetColor'
  },
  {
    id: 'worktopMaterial',
    question: 'Worktop material: What worktop material would you like?',
    type: 'text',
    placeholder: 'e.g., Quartz, Granite, Marble, Wood',
    key: 'worktopMaterial'
  },
  {
    id: 'backsplashMaterial',
    question: 'Backsplash material: What backsplash material do you prefer?',
    type: 'text',
    placeholder: 'e.g., Tile, Stone, Glass, Metal',
    key: 'backsplashMaterial'
  },
  {
    id: 'budget',
    question: 'Budget range: What is your budget range?',
    type: 'text',
    placeholder: 'e.g., $5,000 - $10,000',
    key: 'budget'
  },
  {
    id: 'timeline',
    question: 'Timeline: What is your timeline?',
    type: 'text',
    placeholder: 'e.g., 3 months, 6 months, 1 year',
    key: 'timeline'
  },
  {
    id: 'prompt',
    question: 'Additional prompt: Any additional preferences or requirements?',
    type: 'textarea',
    placeholder: 'Tell us more about your vision...',
    key: 'prompt'
  },
  {
    id: 'images',
    question: 'Image upload: Upload photos of your kitchen (1-5 images)',
    type: 'images',
    key: 'images'
  }
];

let currentQuestionIndex = 0;
let userSelections = {};
let uploadedImages = [];

// Initialize chat
document.addEventListener('DOMContentLoaded', () => {
  askNextQuestion();
  setupImageUpload();
});

function askNextQuestion() {
  if (currentQuestionIndex >= questions.length) {
    // All questions answered, generate images
    generateImages();
    return;
  }

  const question = questions[currentQuestionIndex];
  showQuestion(question);
}

function showQuestion(question) {
  const inputContainer = document.getElementById('inputContainer');
  inputContainer.innerHTML = '';

  // Show question in chat
  addMessage('assistant', question.question);

  // Create input based on question type
  let inputHTML = '';

  if (question.type === 'choice') {
    inputHTML = `
      <div class="flex flex-wrap gap-3">
        ${question.options.map(option => `
          <button 
            onclick="selectOption('${question.key}', '${option}')"
            class="px-6 py-3.5 bg-white border-2 border-slate-200 rounded-xl hover:border-slate-900 hover:bg-slate-900 hover:text-white transition-all duration-300 font-medium text-slate-700 shadow-sm hover:shadow-md">
            ${option}
          </button>
        `).join('')}
      </div>
    `;
  } else if (question.type === 'text') {
    inputHTML = `
      <div class="flex gap-3">
        <input 
          type="text" 
          id="textInput_${question.key}"
          placeholder="${question.placeholder}"
          class="flex-1 px-5 py-3.5 border-2 border-slate-200 rounded-xl focus:border-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-900/10 transition-all font-light text-slate-700 placeholder-slate-400"
          onkeypress="if(event.key === 'Enter') submitText('${question.key}')">
        <button 
          onclick="submitText('${question.key}')"
          class="px-8 py-3.5 bg-slate-900 hover:bg-slate-800 text-white rounded-xl transition-all duration-300 font-semibold shadow-lg hover:shadow-xl transform hover:scale-105">
          Continue
        </button>
      </div>
    `;
  } else if (question.type === 'textarea') {
    inputHTML = `
      <div class="space-y-4">
        <textarea 
          id="textInput_${question.key}"
          placeholder="${question.placeholder}"
          rows="4"
          class="w-full px-5 py-4 border-2 border-slate-200 rounded-xl focus:border-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-900/10 resize-none font-light text-slate-700 placeholder-slate-400"></textarea>
        <button 
          onclick="submitText('${question.key}')"
          class="w-full px-8 py-3.5 bg-slate-900 hover:bg-slate-800 text-white rounded-xl transition-all duration-300 font-semibold shadow-lg hover:shadow-xl">
          Continue
        </button>
      </div>
    `;
  } else if (question.type === 'images') {
    inputHTML = `
      <div class="space-y-4">
        <p class="text-sm text-slate-600 font-light">Upload 1-5 high-quality images of your kitchen, then click "Generate My Design" when ready</p>
      </div>
    `;
    document.getElementById('imageUploadSection').classList.remove('hidden');
  }

  inputContainer.innerHTML = inputHTML;
}

function selectOption(key, value) {
  userSelections[key] = value;
  updateSelections(key, value);
  addMessage('user', value);
  currentQuestionIndex++;
  setTimeout(() => askNextQuestion(), 500);
}

function submitText(key) {
  const input = document.getElementById(`textInput_${key}`);
  const value = input.value.trim();
  
  if (!value) {
    alert('Please enter a value');
    return;
  }

  userSelections[key] = value;
  updateSelections(key, value);
  addMessage('user', value);
  currentQuestionIndex++;
  
  // Hide image upload section if it was shown
  if (key === 'images') {
    document.getElementById('imageUploadSection').classList.add('hidden');
  }
  
  setTimeout(() => askNextQuestion(), 500);
}

/**
 * Compress and resize image to reduce file size
 * @param {File} file - Original image file
 * @param {number} maxWidth - Maximum width (default: 1920)
 * @param {number} maxHeight - Maximum height (default: 1920)
 * @param {number} quality - JPEG quality 0-1 (default: 0.85)
 * @param {number} maxSizeMB - Maximum file size in MB (default: 2)
 * @returns {Promise<File>} - Compressed image file
 */
async function compressImage(file, maxWidth = 1920, maxHeight = 1920, quality = 0.85, maxSizeMB = 2) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = (e) => {
      const img = new Image();
      img.onload = () => {
        // Calculate new dimensions
        let width = img.width;
        let height = img.height;
        
        if (width > maxWidth || height > maxHeight) {
          const ratio = Math.min(maxWidth / width, maxHeight / height);
          width = width * ratio;
          height = height * ratio;
        }
        
        // Create canvas and draw resized image
        const canvas = document.createElement('canvas');
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(img, 0, 0, width, height);
        
        // Convert to blob with compression
        canvas.toBlob((blob) => {
          if (!blob) {
            reject(new Error('Failed to compress image'));
            return;
          }
          
          // If still too large, reduce quality further
          const sizeMB = blob.size / (1024 * 1024);
          if (sizeMB > maxSizeMB && quality > 0.5) {
            // Recursively compress with lower quality
            canvas.toBlob((smallerBlob) => {
              if (smallerBlob) {
                const compressedFile = new File([smallerBlob], file.name, {
                  type: 'image/jpeg',
                  lastModified: Date.now()
                });
                resolve(compressedFile);
              } else {
                resolve(file); // Fallback to original
              }
            }, 'image/jpeg', Math.max(0.5, quality - 0.1));
          } else {
            const compressedFile = new File([blob], file.name, {
              type: 'image/jpeg',
              lastModified: Date.now()
            });
            resolve(compressedFile);
          }
        }, 'image/jpeg', quality);
      };
      img.onerror = () => reject(new Error('Failed to load image'));
      img.src = e.target.result;
    };
    reader.onerror = () => reject(new Error('Failed to read file'));
    reader.readAsDataURL(file);
  });
}

function setupImageUpload() {
  const imageUpload = document.getElementById('imageUpload');
  const imagePreview = document.getElementById('imagePreview');

  imageUpload.addEventListener('change', async (e) => {
    const files = Array.from(e.target.files).slice(0, 5);
    uploadedImages = [];
    imagePreview.innerHTML = '';
    
    // Show loading message
    const loadingMsg = document.createElement('div');
    loadingMsg.className = 'text-center text-gray-500 py-4';
    loadingMsg.textContent = 'Processing images...';
    imagePreview.appendChild(loadingMsg);

    let processedCount = 0;
    const totalFiles = files.filter(f => f.type.startsWith('image/')).length;

    for (let index = 0; index < files.length; index++) {
      const file = files[index];
      if (file.type.startsWith('image/')) {
        try {
          // Compress image if it's larger than 1MB
          let processedFile = file;
          if (file.size > 1024 * 1024) { // 1MB
            console.log(`[ASSISTANT] Compressing image: ${file.name} (${(file.size / 1024 / 1024).toFixed(2)} MB)`);
            processedFile = await compressImage(file, 1920, 1920, 0.85, 2);
            console.log(`[ASSISTANT] Compressed to: ${(processedFile.size / 1024 / 1024).toFixed(2)} MB`);
          }
          
          const reader = new FileReader();
          reader.onload = (event) => {
            uploadedImages.push({
              file: processedFile,
              dataUrl: event.target.result
            });

            const imgDiv = document.createElement('div');
            imgDiv.className = 'relative';
            imgDiv.innerHTML = `
              <img src="${event.target.result}" alt="Preview ${index + 1}" class="w-full h-32 object-cover rounded-lg">
              <button onclick="removeImage(${index})" class="absolute top-1 right-1 bg-red-500 text-white rounded-full w-6 h-6 flex items-center justify-center text-xs hover:bg-red-600">
                ×
              </button>
            `;
            // Remove loading message if it exists
            if (loadingMsg.parentNode) {
              loadingMsg.remove();
            }
            imagePreview.appendChild(imgDiv);

            processedCount++;
            // Auto-generate when all images are processed
            if (processedCount === totalFiles && uploadedImages.length > 0) {
              setTimeout(() => {
                sendToAI();
              }, 500);
            }
          };
          reader.readAsDataURL(processedFile);
        } catch (error) {
          console.error(`[ASSISTANT] Error processing image ${file.name}:`, error);
          // Fallback to original file if compression fails
          const reader = new FileReader();
          reader.onload = (event) => {
            uploadedImages.push({
              file: file,
              dataUrl: event.target.result
            });
            
            const imgDiv = document.createElement('div');
            imgDiv.className = 'relative';
            imgDiv.innerHTML = `
              <img src="${event.target.result}" alt="Preview ${index + 1}" class="w-full h-32 object-cover rounded-lg">
              <button onclick="removeImage(${index})" class="absolute top-1 right-1 bg-red-500 text-white rounded-full w-6 h-6 flex items-center justify-center text-xs hover:bg-red-600">
                ×
              </button>
            `;
            if (loadingMsg.parentNode) {
              loadingMsg.remove();
            }
            imagePreview.appendChild(imgDiv);
            
            processedCount++;
            // Auto-generate when all images are processed
            if (processedCount === totalFiles && uploadedImages.length > 0) {
              setTimeout(() => {
                sendToAI();
              }, 500);
            }
          };
          reader.readAsDataURL(file);
        }
      }
    }
  });
}

function removeImage(index) {
  uploadedImages.splice(index, 1);
  const imagePreview = document.getElementById('imagePreview');
  imagePreview.innerHTML = '';
  
  // Re-render remaining images
  uploadedImages.forEach((img, idx) => {
    const imgDiv = document.createElement('div');
    imgDiv.className = 'relative';
    imgDiv.innerHTML = `
      <img src="${img.dataUrl}" alt="Preview ${idx + 1}" class="w-full h-32 object-cover rounded-lg">
      <button onclick="removeImage(${idx})" class="absolute top-1 right-1 bg-red-500 text-white rounded-full w-6 h-6 flex items-center justify-center text-xs hover:bg-red-600">
        ×
      </button>
    `;
    imagePreview.appendChild(imgDiv);
  });
  
  // Reset upload if no images
  if (uploadedImages.length === 0) {
    document.getElementById('imageUpload').value = '';
  }
}

function submitImages() {
  if (uploadedImages.length === 0) {
    alert('Please upload at least one image');
    return;
  }

  userSelections.images = uploadedImages.length;
  updateSelections('images', `${uploadedImages.length} image(s) uploaded`);
  addMessage('user', `Uploaded ${uploadedImages.length} image(s)`);
  currentQuestionIndex++;
  
  document.getElementById('imageUploadSection').classList.add('hidden');
  setTimeout(() => askNextQuestion(), 500);
}

function sendToAI() {
  if (uploadedImages.length === 0) {
    alert('Please upload at least one image');
    return;
  }
  
  // Mark images as submitted
  userSelections.images = uploadedImages.length;
  updateSelections('images', `${uploadedImages.length} image(s) uploaded`);
  addMessage('user', `Sending ${uploadedImages.length} image(s) to AI for generation...`);
  
  // Hide image upload section and show loading
  document.getElementById('imageUploadSection').classList.add('hidden');
  
  // Generate images
  generateImages();
}

function addMessage(sender, text) {
  const chatMessages = document.getElementById('chatMessages');
  const messageDiv = document.createElement('div');
  messageDiv.className = `flex items-start gap-4 chat-message ${sender === 'user' ? 'flex-row-reverse' : ''}`;

  if (sender === 'assistant') {
    messageDiv.innerHTML = `
      <div class="flex-shrink-0 w-10 h-10 rounded-xl premium-gradient flex items-center justify-center shadow-md">
        <svg class="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
        </svg>
      </div>
      <div class="flex-1 bg-slate-50 rounded-2xl rounded-tl-sm p-5 border border-slate-200/60 shadow-sm">
        <p class="text-slate-800 leading-relaxed font-light">${text}</p>
      </div>
    `;
  } else {
    messageDiv.innerHTML = `
      <div class="flex-shrink-0 w-10 h-10 rounded-xl bg-slate-200 flex items-center justify-center shadow-sm">
        <svg class="w-5 h-5 text-slate-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
        </svg>
      </div>
      <div class="flex-1 bg-slate-900 text-white rounded-2xl rounded-tr-sm p-5 shadow-md">
        <p class="leading-relaxed font-light">${text}</p>
      </div>
    `;
  }

  chatMessages.appendChild(messageDiv);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function updateSelections(key, value) {
  const selectionsDisplay = document.getElementById('selectionsDisplay');
  
  // Remove placeholder if exists
  const placeholder = selectionsDisplay.querySelector('.text-center');
  if (placeholder && placeholder.querySelector('.text-slate-500')) {
    placeholder.remove();
  }

  // Update or add selection
  let selectionDiv = document.getElementById(`selection_${key}`);
  if (!selectionDiv) {
    selectionDiv = document.createElement('div');
    selectionDiv.id = `selection_${key}`;
    selectionDiv.className = 'selection-card bg-gradient-to-br from-slate-50 to-white border border-slate-200/60 rounded-xl p-5 mb-4';
    selectionsDisplay.appendChild(selectionDiv);
  }

  const label = questions.find(q => q.key === key)?.question || key;
  // Extract just the question part (remove "Question: " prefix if exists)
  const cleanLabel = label.split(':')[0].trim();
  selectionDiv.innerHTML = `
    <div class="flex items-start justify-between gap-3">
      <div class="flex-1">
        <div class="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">${cleanLabel}</div>
        <div class="text-base font-medium text-slate-900 leading-relaxed">${value}</div>
      </div>
      <div class="flex-shrink-0 w-6 h-6 rounded-full bg-emerald-100 flex items-center justify-center">
        <svg class="w-4 h-4 text-emerald-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
        </svg>
      </div>
    </div>
  `;
}

// Progress simulation function
function updateProgress(percentage, text) {
  const progressBar = document.getElementById('progressBar');
  const progressPercentage = document.getElementById('progressPercentage');
  const loadingText = document.getElementById('loadingText');
  
  if (progressBar) {
    progressBar.style.width = percentage + '%';
  }
  if (progressPercentage) {
    progressPercentage.textContent = Math.round(percentage) + '%';
  }
  if (loadingText) {
    loadingText.textContent = text;
  }
}

async function generateImages() {
  const inputContainer = document.getElementById('inputContainer');
  const loadingState = document.getElementById('loadingState');
  const resultsSection = document.getElementById('resultsSection');
  
  inputContainer.innerHTML = '';
  loadingState.classList.remove('hidden');
  updateProgress(0, 'Preparing your request...');
  addMessage('assistant', 'Perfect! I\'m generating your kitchen design based on your preferences. This may take a moment...');

  // Declare progressInterval outside try block so it's accessible in catch
  let progressInterval = null;
  
  try {
    // Simulate progress updates
    progressInterval = setInterval(() => {
      const currentProgress = parseInt(document.getElementById('progressPercentage').textContent);
      if (currentProgress < 90) {
        const increment = Math.random() * 10 + 5; // Random increment between 5-15%
        const newProgress = Math.min(currentProgress + increment, 90);
        
        if (newProgress < 30) {
          updateProgress(newProgress, 'Analyzing your images...');
        } else if (newProgress < 60) {
          updateProgress(newProgress, 'Processing your preferences...');
        } else if (newProgress < 90) {
          updateProgress(newProgress, 'Generating your design with AI...');
        }
      }
    }, 500);

    // Prepare form data
    const formData = new FormData();
    formData.append('selections', JSON.stringify(userSelections));
    
    // Add uploaded images (FastAPI expects List[UploadFile])
    uploadedImages.forEach((img, index) => {
      formData.append('images', img.file, img.file.name || `image-${index}.jpg`);
    });

    updateProgress(20, 'Sending request to AI...');

    let response;
    try {
      console.log('[ASSISTANT] Sending POST request to /api/assistant/generate');
      console.log('[ASSISTANT] Form data keys:', Array.from(formData.keys()));
      console.log('[ASSISTANT] User selections:', userSelections);
      console.log('[ASSISTANT] Uploaded images count:', uploadedImages.length);
      
      response = await fetch('/api/assistant/generate', {
        method: 'POST',
        body: formData,
        credentials: 'include' // Include cookies for authentication
      });
      
      console.log('[ASSISTANT] Response received:', response.status, response.statusText);
      console.log('[ASSISTANT] Response headers:', Object.fromEntries(response.headers.entries()));
    } catch (networkError) {
      // Network error - request didn't even complete
      clearInterval(progressInterval);
      console.error('[ASSISTANT] Network error:', networkError);
      const errorMsg = `Network error: ${networkError.message}. Please check your connection and try again.`;
      throw new Error(errorMsg);
    }

    updateProgress(70, 'AI is generating your design...');

    if (!response.ok) {
      clearInterval(progressInterval);
      // Try to extract error message from response
      let errorMessage = `Server error (${response.status}): Failed to generate images`;
      let errorData = null;
      
      try {
        // Clone response to read it without consuming it
        const responseClone = response.clone();
        errorData = await responseClone.json();
        console.error('[ASSISTANT] Backend error (JSON):', errorData);
        errorMessage = errorData.detail || errorData.message || errorData.error || errorMessage;
        if (errorData.error_type) {
          errorMessage = `${errorData.error_type}: ${errorMessage}`;
        }
      } catch (e) {
        // If response is not JSON, try to get text
        try {
          const responseClone = response.clone();
          const errorText = await responseClone.text();
          console.error('[ASSISTANT] Backend error (text):', errorText);
          // Try to parse as HTML and extract text, or clean up the error message
          if (errorText.includes('<html>') || errorText.includes('nginx')) {
            // Extract just the error message, remove nginx/server details
            const match = errorText.match(/(\d+\s+[^<\n]+)/i);
            errorMessage = match ? match[1].trim() : `Request failed (${response.status})`;
          } else {
            errorMessage = errorText || errorMessage;
          }
        } catch (e2) {
          console.error('[ASSISTANT] Could not parse error response:', e2);
          errorMessage = `Server returned status ${response.status} ${response.statusText}`;
        }
      }
      
      // Clean up error message - remove nginx/server details
      errorMessage = errorMessage.replace(/nginx\/[\d.]+.*?\)/gi, '').replace(/\(Ubuntu\)/gi, '').trim();
      if (errorMessage.includes('413')) {
        errorMessage = 'Image file is too large. Please use a smaller image or compress it.';
      }
      
      // Check if this is an upgrade-required error
      if (errorData && errorData.upgrade_required) {
        const upgradeError = new Error(errorMessage);
        upgradeError.upgradeRequired = true;
        upgradeError.redirectUrl = errorData.redirect_url || '/pricing';
        throw upgradeError;
      }
      
      // Check for subscription/access errors
      if (response.status === 403 || errorMessage.toLowerCase().includes('subscription') || errorMessage.toLowerCase().includes('upgrade') || errorMessage.toLowerCase().includes('access denied')) {
        const upgradeError = new Error(errorMessage);
        upgradeError.upgradeRequired = true;
        upgradeError.redirectUrl = '/pricing';
        throw upgradeError;
      }
      
      throw new Error(errorMessage);
    }

    const result = await response.json();
    
    clearInterval(progressInterval);
    updateProgress(100, 'Complete!');
    
    // Small delay to show 100%
    await new Promise(resolve => setTimeout(resolve, 500));
    
    loadingState.classList.add('hidden');
    resultsSection.classList.remove('hidden');
    
    // Display generated images (only show the first one)
    const generatedImages = document.getElementById('generatedImages');
    generatedImages.innerHTML = '';
    
    if (result.images && result.images.length > 0) {
      // Only display the first image
      const imageUrl = result.images[0];
      const imgDiv = document.createElement('div');
      imgDiv.className = 'relative group w-full';
      imgDiv.innerHTML = `
        <div class="w-full rounded-3xl overflow-hidden bg-slate-100 border-2 border-slate-200/60 shadow-2xl group-hover:shadow-3xl transition-all duration-300 p-4 sm:p-6">
          <div class="rounded-2xl overflow-hidden bg-white">
            <img src="${imageUrl}" alt="AI Generated Design" class="w-full h-auto object-contain group-hover:scale-[1.02] transition-transform duration-500">
          </div>
        </div>
        <div class="mt-6 text-center px-4">
          <p class="text-lg sm:text-xl font-semibold text-slate-900 mb-2">Your AI-Generated Kitchen Design</p>
          <p class="text-sm sm:text-base text-slate-500 font-light mb-4">Professional kitchen design concept</p>
          <button 
            onclick="downloadImage('${imageUrl}')"
            class="inline-flex items-center gap-2 px-6 py-3 premium-gradient text-white font-semibold rounded-xl hover:shadow-xl transition-all duration-300 shadow-lg transform hover:scale-[1.02]">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
            </svg>
            Download Image
          </button>
        </div>
      `;
      generatedImages.appendChild(imgDiv);
    } else {
      generatedImages.innerHTML = '<div class="text-center py-12 px-4"><p class="text-slate-600 font-light">No images generated. Please try again.</p></div>';
    }

    addMessage('assistant', 'Here is your AI-generated kitchen design!');
    
  } catch (error) {
    console.error('Error generating images:', error);
    if (progressInterval) {
      clearInterval(progressInterval);
    }
    loadingState.classList.add('hidden');
    
    // Display the actual error message to the user
    const errorMessage = error.message || 'Sorry, there was an error generating your design. Please try again.';
    addMessage('assistant', `Error: ${errorMessage}`);
    
    // Show error notification with upgrade button if needed
    const chatMessages = document.getElementById('chatMessages');
    const errorDiv = document.createElement('div');
    
    if (error.upgradeRequired) {
      // Show upgrade prompt
      errorDiv.className = 'mt-4 p-6 bg-gradient-to-r from-purple-50 to-blue-50 border border-purple-200/60 rounded-2xl shadow-sm';
      errorDiv.innerHTML = `
        <div class="flex items-start gap-4">
          <div class="flex-shrink-0 w-12 h-12 rounded-xl bg-gradient-to-r from-purple-600 to-blue-600 flex items-center justify-center">
            <svg class="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z" />
            </svg>
          </div>
          <div class="flex-1">
            <h3 class="text-lg font-semibold text-slate-900 mb-2">Upgrade Required</h3>
            <p class="text-slate-700 font-light mb-4 leading-relaxed">${errorMessage}</p>
            <a href="${error.redirectUrl || '/pricing'}" class="inline-flex items-center gap-2 px-6 py-3 bg-gradient-to-r from-purple-600 to-blue-600 text-white rounded-xl font-semibold hover:shadow-lg transition-all">
              View Plans
              <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
              </svg>
            </a>
          </div>
        </div>
      `;
    } else {
      // Regular error
      errorDiv.className = 'mt-4 p-5 bg-red-50/80 border border-red-200/60 rounded-2xl shadow-sm backdrop-blur-sm';
      errorDiv.innerHTML = `
        <div class="flex items-start gap-3">
          <div class="flex-shrink-0 w-10 h-10 rounded-xl bg-red-100 flex items-center justify-center">
            <svg class="w-5 h-5 text-red-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          </div>
          <div class="flex-1">
            <p class="text-sm font-medium text-red-900 leading-relaxed">${errorMessage}</p>
          </div>
        </div>
      `;
    }
    
    chatMessages.appendChild(errorDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }
}

// Download image function
function downloadImage(imageUrl) {
  try {
    // Create a temporary anchor element to trigger download
    const link = document.createElement('a');
    link.href = imageUrl;
    
    // Extract filename from URL or use a default name
    const urlParts = imageUrl.split('/');
    const filename = urlParts[urlParts.length - 1] || 'ai-generated-design.jpg';
    
    // Set download attribute with filename
    link.download = filename;
    
    // Append to body, click, and remove
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  } catch (error) {
    console.error('Error downloading image:', error);
    // Fallback: open in new tab if download fails
    window.open(imageUrl, '_blank');
  }
}
