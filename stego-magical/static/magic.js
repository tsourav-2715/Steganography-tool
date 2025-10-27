// Starfield background effect - like a night sky with twinkling stars
const canvas = document.getElementById("magicDust");
if (canvas) {
  const ctx = canvas.getContext("2d");
  let W = canvas.width = innerWidth;
  let H = canvas.height = innerHeight;
  window.onresize = ()=>{ W = canvas.width = innerWidth; H = canvas.height = innerHeight; };

  const stars = [];
  const shootingStars = [];

  // Create starfield
  for (let i = 0; i < 200; i++) {
    stars.push({
      x: Math.random() * W,
      y: Math.random() * H,
      size: Math.random() * 2 + 0.5, // Star size: 0.5 to 2.5
      brightness: Math.random() * 0.8 + 0.2, // Brightness: 0.2 to 1.0
      twinkleSpeed: Math.random() * 0.02 + 0.005, // Twinkle speed
      twinkleOffset: Math.random() * Math.PI * 2, // Random twinkle phase
      color: Math.random() > 0.3 ? // 70% white, 30% colored
        [255, 255, 255] : // White stars
        [Math.random() * 100 + 155, Math.random() * 100 + 155, 255] // Blue-ish stars
    });
  }

  // Create a few shooting stars
  for (let i = 0; i < 3; i++) {
    shootingStars.push({
      x: -10,
      y: Math.random() * H * 0.6 + H * 0.2, // Upper 60% of screen
      length: Math.random() * 80 + 40,
      speed: Math.random() * 3 + 2,
      life: 0,
      maxLife: Math.random() * 100 + 50
    });
  }

  function draw() {
    // Create deep space background
    ctx.fillStyle = 'rgba(0, 5, 15, 0.1)'; // Very subtle dark blue overlay
    ctx.fillRect(0, 0, W, H);

    // Draw stars
    for (let star of stars) {
      // Create twinkling effect
      const twinkle = Math.sin(Date.now() * star.twinkleSpeed + star.twinkleOffset) * 0.3 + 0.7;
      const alpha = star.brightness * twinkle;

      // Create star glow effect
      const gradient = ctx.createRadialGradient(star.x, star.y, 0, star.x, star.y, star.size * 2);
      gradient.addColorStop(0, `rgba(${star.color[0]}, ${star.color[1]}, ${star.color[2]}, ${alpha})`);
      gradient.addColorStop(1, `rgba(${star.color[0]}, ${star.color[1]}, ${star.color[2]}, 0)`);

      ctx.beginPath();
      ctx.fillStyle = gradient;
      ctx.arc(star.x, star.y, star.size * 2, 0, Math.PI * 2);
      ctx.fill();

      // Draw star core
      ctx.beginPath();
      ctx.fillStyle = `rgba(${star.color[0]}, ${star.color[1]}, ${star.color[2]}, ${alpha * 0.8})`;
      ctx.arc(star.x, star.y, star.size * 0.5, 0, Math.PI * 2);
      ctx.fill();
    }

    // Draw shooting stars
    for (let i = shootingStars.length - 1; i >= 0; i--) {
      const shootingStar = shootingStars[i];

      if (shootingStar.life < shootingStar.maxLife) {
        shootingStar.x += shootingStar.speed;
        shootingStar.y += shootingStar.speed * 0.3; // Slight downward drift
        shootingStar.life++;

        // Draw shooting star trail
        const gradient = ctx.createLinearGradient(
          shootingStar.x,
          shootingStar.y,
          shootingStar.x - shootingStar.length,
          shootingStar.y - shootingStar.length * 0.3
        );
        gradient.addColorStop(0, 'rgba(255, 255, 255, 0.8)');
        gradient.addColorStop(0.5, 'rgba(255, 255, 255, 0.4)');
        gradient.addColorStop(1, 'rgba(255, 255, 255, 0)');

        ctx.beginPath();
        ctx.strokeStyle = gradient;
        ctx.lineWidth = 2;
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.moveTo(shootingStar.x, shootingStar.y);
        ctx.lineTo(shootingStar.x - shootingStar.length, shootingStar.y - shootingStar.length * 0.3);
        ctx.stroke();

        // Draw shooting star head
        ctx.beginPath();
        ctx.fillStyle = 'rgba(255, 255, 255, 0.9)';
        ctx.arc(shootingStar.x, shootingStar.y, 1.5, 0, Math.PI * 2);
        ctx.fill();
      } else {
        // Reset shooting star
        shootingStar.x = -10;
        shootingStar.y = Math.random() * H * 0.6 + H * 0.2;
        shootingStar.life = 0;
        shootingStar.length = Math.random() * 80 + 40;
        shootingStar.speed = Math.random() * 3 + 2;
        shootingStar.maxLife = Math.random() * 100 + 50;
      }
    }

    requestAnimationFrame(draw);
  }
  draw();

  // click sparkles (wand effect)
  document.addEventListener('click', (e)=>{
    for (let i=0;i<18;i++){
      (function(i){
        const spark = {x:e.clientX, y:e.clientY, r: Math.random()*2+1, dx: (Math.random()-0.5)*6, dy:(Math.random()-0.5)*6, alpha:1};
        const t = setInterval(()=>{
          ctx.beginPath();
          ctx.fillStyle = `rgba(255,255,255,${spark.alpha})`;
          ctx.arc(spark.x, spark.y, spark.r, 0, Math.PI*2);
          ctx.fill();
          spark.x += spark.dx; spark.y += spark.dy; spark.alpha -= 0.04;
          if (spark.alpha <= 0) clearInterval(t);
        }, 16);
      })(i);
    }
  });
}
