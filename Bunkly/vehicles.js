// Approximate claimed mileage (km per litre). The app applies a real-world factor and an age factor on top.
// Values are rounded, typical figures and are only a starting point; users can edit mileage.
const VEHICLES = [
  // Bikes & scooters (petrol)
  ["Hero Splendor Plus",65],["Hero HF Deluxe",70],["Hero Passion Pro",60],["Hero Glamour",55],["Hero Xtreme 160R",48],["Hero Destiny 125",55],["Hero Maestro Edge 125",50],
  ["Honda Shine 125",55],["Honda Unicorn",55],["Honda SP 125",58],["Honda Hornet 2.0",45],["Honda Activa 6G",50],["Honda Dio",50],
  ["Bajaj Platina",70],["Bajaj CT 100",70],["Bajaj Pulsar 125",52],["Bajaj Pulsar 150",50],["Bajaj Pulsar NS200",40],["Bajaj Avenger Street 160",45],["Bajaj Chetak (petrol-equivalent)",55],
  ["TVS Apache RTR 160",45],["TVS Apache RTR 200",40],["TVS Star City Plus",65],["TVS Raider 125",56],["TVS Jupiter",50],["TVS Ntorq 125",47],["TVS XL100",55],
  ["Yamaha FZ-S",45],["Yamaha R15",40],["Yamaha MT-15",42],["Yamaha Fascino 125",55],["Yamaha RayZR",55],
  ["Suzuki Access 125",50],["Suzuki Gixxer",45],["Suzuki Burgman Street",50],
  ["Royal Enfield Classic 350",35],["Royal Enfield Bullet 350",35],["Royal Enfield Hunter 350",36],["Royal Enfield Meteor 350",35],["Royal Enfield Himalayan",30],["Royal Enfield Interceptor 650",25],["Royal Enfield Continental GT 650",25],
  ["KTM Duke 200",35],["KTM Duke 390",28],["Jawa 42",32],["Yezdi Roadster",30],
  // Cars (petrol)
  ["Maruti Alto K10",22],["Maruti S-Presso",21],["Maruti Wagon R",22],["Maruti Swift",21],["Maruti Dzire",22],["Maruti Baleno",21],["Maruti Celerio",24],["Maruti Ertiga",17],["Maruti Brezza",17],["Maruti Fronx",20],["Maruti Eeco",16],["Maruti Ciaz",20],["Maruti Grand Vitara",20],
  ["Hyundai Grand i10 Nios",20],["Hyundai i20",19],["Hyundai Venue",18],["Hyundai Creta",16],["Hyundai Verna",18],["Hyundai Aura",20],["Hyundai Exter",19],
  ["Tata Tiago",20],["Tata Punch",19],["Tata Altroz",19],["Tata Nexon",17],["Tata Harrier (petrol-equivalent)",14],
  ["Honda City",17],["Honda Amaze",18],["Honda Elevate",16],
  ["Kia Sonet",18],["Kia Seltos",16],["Kia Carens",15],
  ["Renault Kwid",21],["Renault Triber",19],["Renault Kiger",19],["Nissan Magnite",19],["Skoda Slavia",18],["Volkswagen Virtus",18],["Volkswagen Polo",17],["Toyota Glanza",21],["Toyota Urban Cruiser Hyryder",20],["MG Hector",14],["MG Astor",15],["Mahindra Thar (petrol)",12],["Mahindra XUV300",17],["Mahindra Bolero (diesel)",14],
  // Diesel cars
  ["Mahindra Scorpio (diesel)",15,"diesel"],["Mahindra Scorpio-N (diesel)",14,"diesel"],["Mahindra XUV700 (diesel)",15,"diesel"],["Mahindra Thar (diesel)",15,"diesel"],
  ["Toyota Innova Crysta (diesel)",12,"diesel"],["Toyota Fortuner (diesel)",11,"diesel"],["Tata Nexon (diesel)",20,"diesel"],["Hyundai Creta (diesel)",19,"diesel"],["Kia Seltos (diesel)",19,"diesel"],["Maruti Ertiga (diesel)",20,"diesel"],
  ["Auto Rickshaw (petrol/CNG-like)",30]
];
