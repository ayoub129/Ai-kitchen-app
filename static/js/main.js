import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { ARButton } from "three/addons/webxr/ARButton.js";
import gsap from "https://cdn.skypack.dev/gsap";
import TWEEN from "https://cdn.jsdelivr.net/npm/@tweenjs/tween.js@18.6.4/dist/tween.esm.js";

let lastFrame = null; // For frame persistence
document.addEventListener("DOMContentLoaded", async () => {
  // DOM elements

  loadPricingOptions();
  const elements = {
    video: document.getElementById("cameraVideo"),
    overlay: document.getElementById("arOverlay"),
    loading: document.getElementById("loadingMessage"),
    config: document.getElementById("configContainer"),
    kitchenOptions: document.querySelector(".kitchen-options"),
    errorMessage: document.getElementById("errorMessage"),
    placeModelBtn: document.getElementById("placeModelBtn"),
    openCustomPanel: document.getElementById("customizationToggleBtn"),
    exitARBtn: document.getElementById("exitARBtn"),
    placementInstruction: document.querySelector(
      ".placement-instruction"
    ),
    arControls: document.querySelector(".ar-controls"),
  };

  // Three.js variables
  let scene, camera, renderer;
  let currentModel = null;
  let arSession = null;
  let hitTestSource = null;
  let referenceSpace = null;
  let planeMeshes = [];
  let placementIndicator;
  let wsConnection = null;
  let lastFrame = null;
  let canPlaceModel = false;
  let panelVisible = false;
  let customizationToggle = null;
  // Application state
  const state = {
    selectedKitchenType: null,
    modelMetadata: null,
    isPlacing: false,
    isBlocked: false,
    isAdjusting: false,
    currentPlacement: null,
    roomData: null,
    modelScale: { x: 1, y: 1, z: 1 },
  };

  const customizationState = {
    currentSelection: null,
    worktops: [],
    tiles: [],
    currentMaterials: {},
  };
  let trialTimer;
  let selectedPlan = null;
  let selectedAmount = null;
  const MAX_TRIAL_TIME = 60;
  // Initialize the application
  async function initialize() {
    try {
      // Check orientation first

      // Check XR support
      if (!(await checkXRSupport())) return;

      // Load model data
      await loadModelManifest();

      // Setup camera feed
      await setupCamera();

      // Initialize Three.js scene
      initializeScene();

      // Setup event listeners
      setupEventListeners();

      // Connect to WebSocket for real-time data
      connectWebSocket();

      elements.loading.style.display = "none";
      elements.config.style.bottom = "10px";
    } catch (error) {
      showError(`Initialization failed: ${error.message}`);
    }
  }

  if (document.getElementById("ARButton")) {
    elements.config.style.bottom = "-100%";
  }
  // Connect to WebSocket for real-time data
  function connectWebSocket() {
    const protocol =
      window.location.protocol === "https:" ? "wss:" : "ws:";
    wsConnection = new WebSocket(
      `${protocol}//${window.location.host}/ws/scan`
    );

    wsConnection.onopen = () => {
      console.log("WebSocket connected");
      // Send initialization message with proper format
      wsConnection.send(
        JSON.stringify({
          type: "init",
          client: "ar-kitchen-scanner",
          // Add dummy values for required fields
          depth_data: [],
          motion_data: {},
          device_position: {},
          timestamp: Date.now(),
        })
      );
    };

    // Update message handler
    wsConnection.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === "heartbeat") return;

        if (data.status === "processing") {
          updatePlaneVisualization(data.planes);
        } else if (data.status === "error") {
          showError(data.message);
        }
      } catch (error) {
        console.error("Error processing message:", error);
      }
    };

    // Update sendScanData function
    function sendScanData(scanData) {
      if (wsConnection && wsConnection.readyState === WebSocket.OPEN) {
        // Include all required fields
        const message = {
          type: "scan_data",
          depth_data: scanData.depth_data,
          motion_data: scanData.motion_data || {},
          device_position: scanData.device_position || {},
          timestamp: Date.now(),
        };
        wsConnection.send(JSON.stringify(message));
      }
    }
  }

  // Send scan data to server
  function sendScanData(data) {
    if (wsConnection && wsConnection.readyState === WebSocket.OPEN) {
      wsConnection.send(JSON.stringify(data));
    }
  }

  // Update updatePlaneVisualization function
  function updatePlaneVisualization(planes) {
    planeMeshes.forEach((mesh) => {
      scene.remove(mesh);
      mesh.geometry.dispose();
      mesh.material.dispose();
    });
    planeMeshes = [];

    planes.forEach((plane) => {
      const geometry = new THREE.PlaneGeometry(
        plane.extent.width,
        plane.extent.height
      );
      const material = new THREE.MeshStandardMaterial({
        color: 0x00ff00,
        transparent: true,
        opacity: 0.3,
        side: THREE.DoubleSide,
      });

      const planeMesh = new THREE.Mesh(geometry, material);
      planeMesh.position.set(
        plane.position.x,
        plane.position.y,
        plane.position.z
      );

      // Align with plane normal
      const normal = new THREE.Vector3(
        plane.normal.x,
        plane.normal.y,
        plane.normal.z
      );
      planeMesh.quaternion.setFromUnitVectors(
        new THREE.Vector3(0, 1, 0),
        normal
      );

      planeMesh.receiveShadow = true;
      scene.add(planeMesh);
      planeMeshes.push(planeMesh);
    });
  }
  // Fetch model data from backend
  async function loadModelManifest() {
    try {
      elements.loading.textContent = "Loading kitchen models...";
      const response = await fetch("/model-manifest");
      const data = await response.json();
      state.modelMetadata = data.models;
      populateKitchenOptions();
    } catch (error) {
      showError("Failed to load kitchen models");
    }
  }

  // Populate kitchen options dynamically
  function populateKitchenOptions() {
    elements.kitchenOptions.innerHTML = Object.entries(
      state.modelMetadata
    )
      .map(
        ([key, value]) => `
                  <div class="kitchen-option" data-value="${key}">
                    <img src="${value.preview}" alt="${value.display_name}">
                    <p>${value.display_name}</p>
                  </div>
                `
      )
      .join("");

    // Add selection handlers
    document.querySelectorAll(".kitchen-option").forEach((option) => {
      option.addEventListener("click", () => {
        document
          .querySelectorAll(".kitchen-option")
          .forEach((opt) => opt.classList.remove("selected"));
        option.classList.add("selected");
        state.selectedKitchenType = option.dataset.value;
      });
    });
  }

  // Convert feet inputs to meters
  function getDimensionsInMeters() {
    const convert = (ft) => ft * 0.3048;
    return {
      length: convert(
        parseFloat(document.getElementById("kitchenLength").value) || 10
      ),
      width: convert(
        parseFloat(document.getElementById("kitchenWidth").value) || 10
      ),
      height: convert(
        parseFloat(document.getElementById("kitchenHeight").value) || 8
      ),
    };
  }

  async function loadAndPositionModel() {
    try {
      showLoading("Preparing AR experience...");

      // Clear previous model
      if (currentModel) {
        scene.remove(currentModel);
        disposeModel(currentModel);
        currentModel = null;
      }

      const dimensions = getDimensionsInMeters();
      const scanData = {
        type: state.selectedKitchenType,
        ...dimensions,
      };

      const response = await fetch("/process-scan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(scanData),
      });

      if (!response.ok) {
        if (response.status === 403) {
          showUpgradeModal();
          endXRSession();
          return;
        }
        throw new Error(`Server error: ${response.status}`);
      }

      const result = await response.json();
      if (result.status !== "success") throw new Error(result.message);

      const modelUrl = result.data.model_url;
      const loader = new GLTFLoader();

      // Load model with proper materials and textures
      const gltf = await loader.loadAsync(modelUrl);

      // Process loaded model
      currentModel = gltf.scene;

      // Set scale from server data (convert cm to meters)
      currentModel.scale.set(
        result.data.scale.x * 0.01,
        result.data.scale.y * 0.01,
        result.data.scale.z * 0.01
      );

      // Center model in scene
      const box = new THREE.Box3().setFromObject(currentModel);
      const center = box.getCenter(new THREE.Vector3());
      currentModel.position.sub(center);

      // Configure materials and shadows
      currentModel.traverse((child) => {
        if (child.isMesh) {
          child.castShadow = true;
          child.receiveShadow = true;

          // Enable texture filtering for better quality
          if (child.material.map) {
            child.material.map.anisotropy =
              renderer.capabilities.getMaxAnisotropy();
          }
        }
      });

      scene.add(currentModel);
      currentModel.visible = false;

      // Initialize AR session
      await initializeARSession();

      // Set placement mode
      const customBtn = document.createElement("button");
      customBtn.className = "customization-toggle";
      customBtn.id = "customizationToggleBtn"; // Match CSS selector
      customBtn.style.display = "none";
      customBtn.innerHTML = `
        <svg viewBox="0 0 24 24" fill="#ffffff" class="w-[10px] h-[10px]" xmlns="http://www.w3.org/2000/svg">
          <g id="SVGRepo_bgCarrier" stroke-width="0"></g>
          <g id="SVGRepo_tracerCarrier" stroke-linecap="round" stroke-linejoin="round"></g>
          <g id="SVGRepo_iconCarrier">
            <path d="M9.71069 18.2929C10.1012 18.6834 10.7344 18.6834 11.1249 18.2929L16.0123 13.4006C16.7927 12.6195 16.7924 11.3537 16.0117 10.5729L11.1213 5.68254C10.7308 5.29202 10.0976 5.29202 9.70708 5.68254C9.31655 6.07307 9.31655 6.70623 9.70708 7.09676L13.8927 11.2824C14.2833 11.6729 14.2833 12.3061 13.8927 12.6966L9.71069 16.8787C9.32016 17.2692 9.32016 17.9023 9.71069 18.2929Z"
                  fill="#ffffff">
            </path>
          </g>
        </svg>
      `;

      // Add event listener directly to the button
      customBtn.addEventListener("click", () => {
        const panel = document.querySelectorAll(".custom-panel");
        panel.style.left = "0px";
        console.log("Toggle button clicked");
      });
      document.querySelector(".customize-config").appendChild(customBtn);
      elements.customizeToggle = customBtn;
      state.isPlacing = true;
      elements.placementInstruction.textContent =
        "Move your device to find surfaces";
    } catch (error) {
      console.log(
        "Ip block ",
        error.message.includes("403"),
        error.message
      );

      if (error.message.includes("403")) {
        console.log(error.message);
        console.log(
          "Upgrade open goes heeree ",
          error.message.includes("403")
        );
        document.getElementById("upgradeModal").style.display = "block";
        showUpgradeModal();
        endXRSession();
      } else {
        console.error("Model load error:", error);
        showError(`Failed to load kitchen model: ${error.message}`);
        loadErrorModel();
      }
    } finally {
      hideLoading();
    }
  }
  // Helper function to clean up resources
  function disposeModel(model) {
    model.traverse((child) => {
      if (child.isMesh) {
        child.geometry.dispose();
        if (Array.isArray(child.material)) {
          child.material.forEach((m) => m.dispose());
        } else {
          child.material?.dispose();
        }
      }
    });
  }
  // Check XR support
  async function checkXRSupport() {
    if (!navigator.xr) {
      showError("WebXR not supported in this browser");
      return false;
    }

    try {
      const supported = await navigator.xr.isSessionSupported(
        "immersive-ar"
      );
      if (!supported) {
        showError("AR not available on this device");
        return false;
      }
      return true;
    } catch (error) {
      showError(`XR check failed: ${error.message}`);
      return false;
    }
  }

  // End XR session
  async function endXRSession() {
    try {
      if (arSession && !arSession.ended) {
        await arSession.end();
      }
    } catch (error) {
      console.error("Session termination error:", error);
    } finally {
      cleanupSession();
    }
  }
  function loadErrorModel() {
    // Simple fallback cube
    const geometry = new THREE.BoxGeometry(1, 1, 1);
    const material = new THREE.MeshBasicMaterial({
      color: 0xff0000,
      wireframe: true,
    });
    currentModel = new THREE.Mesh(geometry, material);
    scene.add(currentModel);
  }

  // Cleanup session resources
  function cleanupSession() {
    clearInterval(trialTimer);
    if (hitTestSource) {
      hitTestSource.cancel();
      hitTestSource = null;
    }
    if (wsConnection) {
      state.intentionalDisconnect = true;
      wsConnection.close();
      wsConnection = null;
    }
    referenceSpace = null;
    renderer.setAnimationLoop(null);
    arSession = null;

    if (currentModel) currentModel.visible = false;

    // Hide AR controls
    elements.arControls.style.display = "none";
    elements.placementInstruction.style.display = "none";

    // Show config panel
    elements.config.style.bottom = "20px";
  }
  // Handle 403 errors from server
  async function handleApiError(error) {
    if (error.status === 403) {
      // showUpgradeModal();
      endXRSession();
    } else {
      showError(error.message);
    }
  }
  // In initializeARSession function
  async function initializeARSession() {
    try {
      const existingButton = document.querySelector(".ar-button");
      if (existingButton) existingButton.remove();

      const arButton = ARButton.createButton(renderer, {
        requiredFeatures: ["local", "hit-test"],
        optionalFeatures: ["dom-overlay"],
        domOverlay: { root: elements.overlay },
      });

      renderer.xr.addEventListener("sessionstart", async (event) => {
        try {
          const response = await fetch("/api/subscribe/trial-time");
          const data = await response.json();

          // If the user has a subscription, do not start the trial timer
          if (data.subscription__not_current_user) {
            window.location.href = "/sign-in";
            endXRSession();
          }
          if (!data.subscription) {
            startTrialTimer();
          }
          arSession = renderer.xr.getSession();
          console.log("AR session started");

          // Show controls immediately when session starts
          elements.arControls.style.display = "flex";
          elements.placementInstruction.style.display = "block";

          // Add session end listener
          arSession.addEventListener("end", () => {
            cleanupSession();
          });

          await arSession.updateRenderState({
            depthNear: 0.1,
            depthFar: 100.0,
            baseLayer: new XRWebGLLayer(arSession, renderer.getContext()),
          });

          try {
            referenceSpace = await arSession.requestReferenceSpace(
              "local-floor"
            );
          } catch (error) {
            console.log("Using local reference space");
            referenceSpace = await arSession.requestReferenceSpace(
              "local"
            );
          }

          const viewerSpace = await arSession.requestReferenceSpace(
            "viewer"
          );
          hitTestSource = await arSession.requestHitTestSource({
            space: viewerSpace,
            entityTypes: ["plane"],
          });

          createPlacementIndicator();

          renderer.setAnimationLoop((timestamp, frame) => {
            TWEEN.update(); // Add this line
            lastFrame = frame;
            if (frame) updatePlacement(frame);
            renderer.render(scene, camera);
          });
        } catch (sessionError) {
          console.error("AR session error:", sessionError);
          showError("Failed to start AR session");
          cleanupSession();
        }
      });

      // Handle AR button click
      arButton.addEventListener("click", () => {
        elements.config.style.bottom = "-100%"; // Hide config panel
      });

      document.body.appendChild(arButton);
    } catch (error) {
      showError(`AR initialization failed: ${error.message}`);
      elements.config.style.bottom = "20px";
    }
  }

  function updatePlacement(frame) {
    lastFrame = frame;
    if (!hitTestSource || !placementIndicator) return;

    const hitTestResults = frame.getHitTestResults(hitTestSource);
    placementIndicator.visible = hitTestResults.length > 0;

    if (placementIndicator.visible) {
      const pose = hitTestResults[0].getPose(referenceSpace);

      // Add safety checks for pose data
      if (!pose || !pose.transform) {
        console.warn("Invalid pose data");
        return;
      }

      placementIndicator.position.copy(pose.transform.position);

      // Proper matrix handling for surface normal calculation
      try {
        const xrMatrix = new THREE.Matrix4().fromArray(
          pose.transform.matrix
        );
        const normalMatrix = new THREE.Matrix3().getNormalMatrix(
          xrMatrix
        );
        const normal = new THREE.Vector3(0, 1, 0).applyNormalMatrix(
          normalMatrix
        );

        // Ensure valid normal vector
        if (normal.length() > 0) {
          placementIndicator.quaternion.setFromUnitVectors(
            new THREE.Vector3(0, 1, 0),
            normal.normalize()
          );
        }
      } catch (error) {
        console.warn("Normal calculation failed:", error);
      }

      // Snap to detected planes
      if (planeMeshes.length > 0) {
        const floorLevel = Math.min(
          ...planeMeshes.map((p) => p.position.y)
        );
        placementIndicator.position.y = floorLevel + 0.001;
      }

      canPlaceModel = true;
    } else {
      canPlaceModel = false;
    }
  }
  // Create placement indicator
  function createPlacementIndicator() {
    const geometry = new THREE.RingGeometry(0.1, 0.15, 32);
    const material = new THREE.MeshBasicMaterial({
      color: 0x00ff00,
      transparent: true,
      opacity: 0.8,
      side: THREE.DoubleSide,
    });
    placementIndicator = new THREE.Mesh(geometry, material);
    placementIndicator.rotation.x = -Math.PI / 2;
    placementIndicator.visible = false;
    scene.add(placementIndicator);
  }

  // Update placement indicator
  function updatePlacementIndicator(frame, refSpace) {
    const hitTestResults = frame.getHitTestResults(hitTestSource);

    if (hitTestResults.length > 0) {
      const pose = hitTestResults[0].getPose(refSpace);
      placementIndicator.position.copy(pose.transform.position);
      placementIndicator.visible = true;

      // Snap to detected planes
      snapToPlane(placementIndicator.position);
    } else {
      placementIndicator.visible = false;
    }
  }

  // Snap position to nearest plane
  function snapToPlane(position) {
    if (planeMeshes.length > 0) {
      // Simple snap to floor (y position)
      const floor = planeMeshes.find(
        (mesh) =>
          mesh.position.y ===
          Math.min(...planeMeshes.map((m) => m.position.y))
      );
      if (floor) {
        position.y = floor.position.y;
      }
    }
  }

  function placeModel() {
    if (!placementIndicator.visible || !currentModel || !lastFrame) {
      console.log("Placement conditions not met");
      return false;
    }

    try {
      const hitTestResults = lastFrame.getHitTestResults(hitTestSource);
      if (hitTestResults.length > 0) {
        const pose = hitTestResults[0].getPose(referenceSpace);

        // Calculate model position adjustment
        currentModel.position.copy(pose.transform.position);
        currentModel.quaternion.copy(pose.transform.orientation);
        currentModel.visible = true;

        // Force matrix update for accurate bounding box calculation
        currentModel.updateMatrixWorld(true);

        // Get model dimensions
        const box = new THREE.Box3().setFromObject(currentModel);
        const size = new THREE.Vector3();
        box.getSize(size);

        // Calculate vertical adjustment based on model pivot
        const pivotAdjustment = currentModel.position.y - box.min.y;
        currentModel.position.y =
          placementIndicator.position.y + pivotAdjustment;

        console.log("Model placed at:", currentModel.position);
        return true;
      }
    } catch (error) {
      console.error("Placement failed:", error);
      showError("Couldn't place kitchen. Try moving your device.");
    }
    return false;
  }
  // Add physics helper function
  function addPhysicsToModel(model) {
    // This is a placeholder for actual physics implementation
    model.userData.physicsBody = {
      velocity: new THREE.Vector3(),
      angularVelocity: new THREE.Vector3(),
    };
  }

  function initializeScene() {
    scene = new THREE.Scene();

    // Main camera setup
    camera = new THREE.PerspectiveCamera(
      75,
      window.innerWidth / window.innerHeight,
      0.1,
      1000
    );

    // Lighting setup for realistic rendering
    const ambientLight = new THREE.AmbientLight(0xffffff, 0.8);
    scene.add(ambientLight);

    const directionalLight = new THREE.DirectionalLight(0xffffff, 1.2);
    directionalLight.position.set(2, 5, 3).normalize();
    directionalLight.castShadow = true;
    directionalLight.shadow.mapSize.width = 2048;
    directionalLight.shadow.mapSize.height = 2048;
    scene.add(directionalLight);

    // Renderer configuration
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.xr.enabled = true;
    elements.overlay.appendChild(renderer.domElement);
  }

  // Updated error model
  function loadErrorModel() {
    // Semi-transparent red cube for error visualization
    const geometry = new THREE.BoxGeometry(1, 1, 1);
    const material = new THREE.MeshStandardMaterial({
      color: 0xff0000,
      transparent: true,
      opacity: 0.5,
      metalness: 0.3,
      roughness: 0.8,
    });
    currentModel = new THREE.Mesh(geometry, material);
    scene.add(currentModel);
  }
  // Setup camera feed
  async function setupCamera() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
      });
      elements.video.srcObject = stream;
    } catch (error) {
      showError("Camera access required for AR features");
    }
  }

  // Setup event listeners
  function setupEventListeners() {
    // Step navigation
    document
      .getElementById("nextToLayout")
      .addEventListener("click", () => {
        document
          .querySelectorAll(".config-step")
          .forEach((step) => step.classList.remove("active"));
        document.getElementById("layoutStep").classList.add("active");
      });

    document
      .getElementById("backToDimensions")
      .addEventListener("click", () => {
        document
          .querySelectorAll(".config-step")
          .forEach((step) => step.classList.remove("active"));
        document.getElementById("dimensionStep").classList.add("active");
      });

    function validateInputs() {
      if (!state.selectedKitchenType) {
        throw new Error("Please select a kitchen layout");
      }

      const length = parseFloat(
        document.getElementById("kitchenLength").value
      );
      const width = parseFloat(
        document.getElementById("kitchenWidth").value
      );
      const height = parseFloat(
        document.getElementById("kitchenHeight").value
      );

      if ([length, width, height].some(isNaN)) {
        throw new Error("Please enter valid numbers for all dimensions");
      }

      if (
        length < 1 ||
        length > 50 ||
        width < 1 ||
        width > 50 ||
        height < 1 ||
        height > 10
      ) {
        throw new Error("Dimensions must be between 1 and 50 (feet)");
      }
    }

    // Final confirmation

    document
      .getElementById("confirmKitchenType")
      .addEventListener("click", async () => {
        if (!state.selectedKitchenType) {
          validateInputs();
          showError("Please select a kitchen layout");

          return;
        }
        elements.config.style.bottom = "-100%";
        // Add loading state
        await loadAndPositionModel();
      });

    // In setupEventListeners:
    elements.placeModelBtn.addEventListener("click", () => {
      if (!currentModel) {
        showError("No model loaded!");
        return;
      }

      if (placeModel()) {
        state.isPlacing = false;
        elements.placementInstruction.textContent = "Kitchen placed!";
        if (elements.customizeToggle) {
          elements.customizeToggle.style.display = "block";
          elements.customizeToggle.classList.add("visible");
        }
      } else {
        elements.placementInstruction.textContent =
          "Wait a minute to load kitchen model...";
      }
    });
    document.addEventListener("click", (e) => {
      if (e.target.closest("#customizationToggleBtn")) {
        document
          .getElementById("customizationPanel")
          .classList.toggle("visible");
      }
      if (e.target.closest(".close-panel")) {
        document
          .getElementById("customizationPanel")
          .classList.remove("visible");
      }
    });
    elements.exitARBtn.addEventListener("click", () => {
      endXRSession();
    });
    renderer.domElement.addEventListener("click", () => {
      if (state.isPlacing) {
        placeModel();
      } else if (state.isAdjusting) {
        placeModel();
      }
    });

    // Window resize
    window.addEventListener("resize", () => {
      camera.aspect = window.innerWidth / window.innerHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(window.innerWidth, window.innerHeight);
    });
  }

  // Show loading state
  function showLoading(message) {
    elements.loading.textContent = message;
    elements.loading.style.display = "block";
  }

  // Hide loading state
  function hideLoading() {
    elements.loading.style.display = "none";
  }

  // Show error message
  function showError(message) {
    console.error(message);
    elements.errorMessage.textContent = message;
    elements.errorMessage.style.display = "block";
    setTimeout(() => {
      elements.errorMessage.style.display = "none";
    }, 5000);
  }

  // Tab switching logic
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document
        .querySelectorAll(".tab-btn")
        .forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");

      document.querySelectorAll(".tab-content").forEach((content) => {
        content.classList.remove("active");
        if (content.id === `${btn.dataset.tab}-options`) {
          content.classList.add("active");
        }
      });
    });
  });

  // Enhanced customization loader
  async function loadCustomizationOptions() {
    try {
      const response = await fetch("/customization-options");
      const options = await response.json();

      customizationState.worktops = options.worktops;
      customizationState.tiles = options.tiles;
      customizationState.cabinets = options.cabinets;

      populateOptions("worktops", options.worktops);
      populateOptions("cabinets", options.cabinets);
      populateOptions("tiles", options.tiles);
    } catch (error) {
      showError("Failed to load customization options");
    }
  }

  function populateOptions(type, items) {
    const container = document.getElementById(`${type}-options`);
    container.innerHTML = items
      .map(
        (item) => `
          <div class="option-item" data-type="${type}" data-variant="${item.id
          }">
            <img src="${item.preview}" class="option-thumbnail" alt="${item.name
          }">
            <div class="option-info">
              <h4>${item.name}</h4>
              ${item.price ? `<p>$${item.price}</p>` : ""}
            </div>
          </div>
        `
      )
      .join("");
  }

  // Add real-time preview handling
  document.querySelectorAll(".tab-content").forEach((container) => {
    container.addEventListener("click", async (e) => {
      const optionItem = e.target.closest(".option-item");
      if (!optionItem) return;

      const type = optionItem.dataset.type;
      const variant = optionItem.dataset.variant;

      try {
        await applyCustomization(type, variant);
        showSuccess("Customization applied!");
      } catch (error) {
        showError("Failed to apply customization");
      }
    });
  });

  // Enhanced apply customization with physics validation
  async function applyCustomization(type, variant) {
    if (!currentModel) return;

    // Validate with backend
    const validation = await fetch(
      `/validate-customization/${state.sessionId}`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ type, variant }),
      }
    );

    if (!validation.ok) throw new Error("Validation failed");

    // Apply changes
    switch (type) {
      case "worktops":
        await swapWorktop(variant);
        break;
      case "tiles":
        await swapTiles(variant);
        break;
      case "cabinets":
        await swapCabinetDoors(variant);
        break;
    }

    // Update server state
    await fetch(`/apply-material/${state.sessionId}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ [type]: variant }),
    });
  }

  // New cabinet door swapping function
  async function swapCabinetDoors(variant) {
    const loader = new GLTFLoader();
    const doors = await loader.loadAsync(
      `/components/cabinets/${variant}/model.glb`
    );

    currentModel.traverse((child) => {
      if (child.isMesh && child.name.startsWith("cabinet_door")) {
        const parent = child.parent;
        const newDoor = doors.scene.children[0].clone();
        newDoor.position.copy(child.position);
        newDoor.rotation.copy(child.rotation);
        newDoor.scale.copy(child.scale);
        parent.remove(child);
        parent.add(newDoor);
      }
    });
  }
  // upgrade functionlity

  function showUpgradeModal() {
    // Force hide config container
    gsap.to(elements.config, {
      duration: 0.3,
      bottom: "-100%",
      ease: "power2.inOut",
    });

    // Animate modal entrance
    gsap.fromTo(
      "#upgradeModal",
      { opacity: 0, y: 50 },
      { opacity: 1, y: 0, duration: 0.5, ease: "back.out(1.7)" }
    );

    document.getElementById("upgradeModal").style.display = "block";
    loadPricingOptions();
  }

  function hideUpgradeModal() {
    document.getElementById("upgradeModal").style.display = "none";
    document.getElementById("payment-section").style.display = "none";
    selectedPlan = null;
    selectedAmount = null;
  }
  function loadPricingOptions() {
    const container = document.getElementById("pricingOptionsContainer");
    container.innerHTML = '<div class="loading">Loading plans...</div>';

    fetch("/api/subscribe/pricing")
      .then((response) => response.json())
      .then((data) => {
        console.log("Pricing fetch", data);
        container.innerHTML = "";
        Object.entries(data).forEach(([planType, price]) => {
          const option = document.createElement("div");
          option.className = "pricing-option";
          option.dataset.amount = price;
          option.dataset.plan = planType;

          option.innerHTML = `
                <h3>${formatPlanName(planType)}</h3>
                <p class="price">${formatPrice(planType, price)}</p>
                ${planType === "yearly"
              ? '<p class="saving">(Save 20%)</p>'
              : ""
            }
                ${planType === "lifetime"
              ? '<p class="saving">(One-time payment)</p>'
              : ""
            }
                <button class="select-plan ">Select</button>
              `;

          option
            .querySelector(".select-plan")
            .addEventListener("click", (e) => {
              selectPlan(planType, price, e);
            });

          container.appendChild(option);
        });
      })
      .catch((error) => {
        console.error("Pricing load failed:", error);
        container.innerHTML =
          '<div class="error">Failed to load plans. Please refresh.</div>';
      });
  }

  function formatPlanName(planType) {
    return planType.charAt(0).toUpperCase() + planType.slice(1);
  }

  function formatPrice(planType, amount) {
    amount = parseFloat(amount); // Convert to number
    if (isNaN(amount)) throw new Error("Invalid amount");
    switch (planType) {
      case "monthly":
        return `$${amount.toFixed(2)}/month`;
      case "yearly":
        return `$${amount.toFixed(2)}/year`;
      case "lifetime":
        return `$${amount.toFixed(2)}`;
      default:
        return `$${amount.toFixed(2)}`;
    }
  }
  function selectPlan(planType, amount, event) {
    // Clear previous selections
    document.querySelectorAll(".pricing-option").forEach((option) => {
      option.classList.remove("selected");
    });

    // Add visual feedback for selection
    event.target.closest(".pricing-option").classList.add("selected");

    // Force reflow to ensure payment section visibility
    document.getElementById("payment-section").style.display = "block";
    void document.getElementById("payment-section").offsetHeight;

    // Update plan details
    selectedPlan = planType;
    selectedAmount = parseFloat(amount);

    document.getElementById("selected-plan").textContent =
      formatPlanName(planType);

    document.getElementById("selected-amount").textContent =
      selectedAmount.toFixed(2);

    // Initialize PayPal button with error handling
    try {
      initializePaypalButton(selectedAmount, planType);
    } catch (error) {
      console.error("PayPal initialization error:", error);
      showError("Failed to initialize payment options. Please refresh.");
    }
  }
  // PayPal Integration
  function initializePaypalButton(amount, planType) {
    amount = parseFloat(amount);
    if (isNaN(amount)) {
      console.error("Invalid amount for PayPal button");
      return;
    }
    const container = document.getElementById("paypal-button-container");
    console.log("PayPal button container:", container);
    container.innerHTML = "";

    // Ensure paypal object is defined
    if (typeof paypal === "undefined") {
      console.error("PayPal SDK not loaded.");
      return;
    }

    paypal
      .Buttons({
        style: {
          layout: "vertical",
          color: "gold",
          shape: "rect",
          label: "paypal",
        },
        createOrder: (data, actions) => {
          return actions.order.create({
            purchase_units: [
              {
                amount: {
                  value: amount.toFixed(2),
                  currency_code: "USD",
                  breakdown: {
                    item_total: {
                      value: amount.toFixed(2),
                      currency_code: "USD",
                    },
                  },
                },
                items: [
                  {
                    name: `${formatPlanName(planType)} Subscription`,
                    description: `Premium ${planType} access`,
                    unit_amount: {
                      value: amount.toFixed(2),
                      currency_code: "USD",
                    },
                    quantity: "1",
                  },
                ],
              },
            ],
          });
        },
        onApprove: (data, actions) => {
          return actions.order.capture().then((details) => {
            return processPayment(details, amount, planType);
          });
        },
        onError: (err) => {
          console.error("PayPal error:", err);
          showError("Payment failed. Please try another method.");
        },
      })
      .render(container);
  }

  async function processPayment(details, amount, planType) {
    try {
      // Ensure error container exists
      const errorContainer = document.getElementById("payment-error");
      if (!errorContainer) {
        console.error("Error container not found");
        return;
      }


      const payload = {
        payment_id: details.purchase_units[0].payments.captures[0].id,
        amount: parseFloat(amount),
        plan: planType
      };

      const response = await fetch("/api/subscribe/verify-upgrade", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Authorization": `Bearer ${getCookie("access_token")}`
        },
        body: JSON.stringify(payload)
      });

      const responseData = await response.json();

      if (!response.ok) {
        throw new Error(responseData.detail || "Payment verification failed");
      }
      if (!response.is_authenticated) {
        window.location.href = "/sign-in";
        return;
      }
      setTimeout(() => window.location.reload(), 1500);

    } catch (error) {
      console.error("Payment Error:", error);
      showError(error.message);

      // Handle authentication errors
      if (error.message.includes("401")) {
        document.cookie = "access_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT";
        window.location.href = "/login";

      }
    }
  }
  // Improved error display
  function showError(message) {
    const container = document.getElementById("payment-error");
    if (!container) return;

    container.innerHTML = `
    <div class="alert">
      <span class="closebtn" onclick="this.parentElement.style.display='none'">&times;</span>
      ${message}
    </div>
  `;
    container.style.display = "block";
  }

  // Helper function to get cookies
  function getCookie(name) {
    const value = `; ${document.cookie}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) return parts.pop().split(";").shift();
  }

  async function startTrialTimer() {
    try {
      const response = await fetch("/api/subscribe/trial-time");
      const data = await response.json();

      if (data.blocked) {
        handleBlockedState();
        return;
      }

      let remainingSeconds = data.remaining;
      let lastUpdate = Date.now();
      let lastSyncTime = Date.now(); // Track last sync separately

      const timer = setInterval(async () => {
        const now = Date.now();
        const elapsed = Math.floor((now - lastUpdate) / 1000);
        remainingSeconds = Math.max(0, remainingSeconds - elapsed);
        lastUpdate = now;

        updateTimerDisplay(remainingSeconds);

        // Sync with the server every 30 seconds
        if (now - lastSyncTime >= 30000) {
          const res = await fetch("/api/subscribe/trial-time");
          const newData = await res.json();
          lastSyncTime = now;

          if (newData.blocked) {
            clearInterval(timer);
            endXRSession();
            showUpgradeModal();
            handleBlockedState();
            return;
          }
          remainingSeconds = newData.remaining;
        }

        if (remainingSeconds <= 0) {
          clearInterval(timer);
          const res = await fetch("/api/subscribe/trial-time");
          const newData = await res.json();
          if (newData.blocked || newData.remaining <= 0) {
            showUpgradeModal();
            handleBlockedState();
            endXRSession();
          } else {
            remainingSeconds = newData.remaining;
            lastSyncTime = Date.now();
          }
        }
      }, 1000);
    } catch (error) {
      console.error("Failed to start timer:", error);
      showError("Failed to initialize session timer");
    }
  }

  // In your handleBlockedState function
  function handleBlockedState() {
    showUpgradeModal();
    disableARFeatures();
    elements.placementInstruction.style.display = "none";
  }
  function disableARFeatures() {
    const buttonsToDisable = [
      elements.placeModelBtn, // Place Kitchen
      elements.exitARBtn, // Exit AR
      elements.customizeToggle, // Customization button
    ];

    buttonsToDisable.forEach((btn) => {
      if (btn) {
        btn.disabled = true;
        btn.style.opacity = "0.5";
        btn.style.cursor = "not-allowed";
      }
    });

    // Disable AR button if exists
    const arButton = document.querySelector(".ar-button");
    if (arButton) {
      arButton.disabled = true;
      arButton.style.opacity = "0.5";
    }
  }
  // Update enableARFeatures function
  function enableARFeatures() {
    const buttonsToEnable = [
      elements.placeModelBtn,
      elements.exitARBtn,
      elements.customizeToggle,
    ];

    buttonsToEnable.forEach((btn) => {
      if (btn) {
        btn.disabled = false;
        btn.style.opacity = "1";
        btn.style.cursor = "pointer";
      }
    });

    // Enable AR button if exists
    const arButton = document.querySelector(".ar-button");
    if (arButton) {
      arButton.disabled = false;
      arButton.style.opacity = "1";
    }

  }
  function updateTimerDisplay(totalSeconds) {
    const mins = String(Math.floor(totalSeconds / 60)).padStart(2, "0");
    const secs = String(Math.floor(totalSeconds % 60)).padStart(2, "0");
    document.getElementById("timer").textContent = `${mins}:${secs}`;
  }

  await initialize();
});